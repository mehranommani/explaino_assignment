"""One source from start to end: read, cut, extract, gate, match names, decide, write, find what is
affected, report. The model steps run first. Everything that changes facts happens in one transaction, so a failure
leaves nothing of the source behind."""

import threading
from collections.abc import Callable
from datetime import date

from kg.graph.fact_index import embed_missing_facts
from kg.graph.models import Fact
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import FactStatus, Node, Rel
from kg.ingest.affected import find_affected
from kg.ingest.audience import link_waiting_audiences, resolve_audience
from kg.ingest.chunk import chunk_source
from kg.ingest.dates import share_start_days
from kg.ingest.decide import Action, Decision, decide, restated
from kg.ingest.extract import extract_source
from kg.ingest.kinds import Kinds
from kg.ingest.overlap import mark_overlap
from kg.ingest.parse import ParsedSource
from kg.ingest.policy import (
    GOVERNANCE,
    Policy,
    about_rule_class,
    policy_facts,
    states_governance,
)
from kg.ingest.relink import link_changes
from kg.ingest.report import IngestReport, build_report
from kg.ingest.resolve import Resolver
from kg.ingest.resolve_source import ResolvedClaim, resolve_extraction
from kg.ingest.schemas import COMPANY_WIDE_RULE, LOCATION_EXCEPTION, DroppedStatement, ExtractionResult
from kg.ingest.store import store_source
from kg.ingest.write import link_dependencies, write_decision
from kg.llm.base import LLMProvider

Extractor = Callable[[ParsedSource], ExtractionResult]


def _governance_decision(rc: ResolvedClaim, fact: Fact, known: Fact | None) -> Decision:
    if known:
        return Decision(Action.CONFIRMED, rc, "the same governance statement is already in the graph", confirms=known)
    return Decision(Action.ADDED, rc, fact.authority, facts=[fact])


class Ingestor:
    def __init__(self, repo: GraphRepository, llm: LLMProvider, today: Callable[[], date] = date.today,
                 extract: Extractor | None = None, embed_fn=None):
        self.repo, self.llm, self.today, self.embed_fn = repo, llm, today, embed_fn
        self._extract = extract or self._extract_with_llm
        self._lock = threading.Lock()  # one source at a time: each decision reads what the last one wrote

    def _extract_with_llm(self, parsed: ParsedSource) -> ExtractionResult:
        source = parsed.source
        return extract_source(self.llm, source, chunk_source(source, bool(parsed.images)), images=parsed.images,
                              kinds=Kinds(self.repo).allowed())

    def ingest(self, parsed: ParsedSource) -> IngestReport:
        with self._lock:
            return self._ingest(parsed)

    def _ingest(self, parsed: ParsedSource) -> IngestReport:
        source, today = parsed.source, self.today()
        earlier = self.repo.get_source(source.id)
        if earlier and earlier.content_hash == source.content_hash:
            return IngestReport(source_id=source.id, outcome="unchanged")
        warnings = self._warnings(source, earlier)

        extraction = self._extract(parsed)
        resolver = Resolver(self.repo, self.llm, today=self.today, **({"embed_fn": self.embed_fn} if self.embed_fn else {}))
        resolved = resolve_extraction(resolver, source, extraction)
        audience = resolve_audience(resolver, source)
        warnings += audience.warnings
        stated = policy_facts(resolver, resolved.claims, source, today, warnings)
        governance = stated.facts
        dropped = [*extraction.dropped, *resolved.dropped]
        claims = []
        for rc in resolved.claims:
            if id(rc) in stated.used:
                continue
            if rc.claim.rule_class == GOVERNANCE and not about_rule_class(rc):
                # Who decides one specific thing ("only X puts a customer into P1") is a rule about that thing,
                # decided like any other rule; only statements about a kind of rule are policy.
                rc.claim = rc.claim.model_copy(update={"rule_class": LOCATION_EXCEPTION if rc.location_id
                                                       else COMPANY_WIDE_RULE})
                claims.append(rc)
            elif rc.claim.rule_class == GOVERNANCE:  # a statement about a kind of rule that is no usable policy
                if not states_governance(source, rc):
                    why = "governance is read from approved documents and decision notes only"
                elif id(rc) in stated.refused:
                    why = stated.refused[id(rc)]
                else:
                    why = "not a usable governance statement: the value does not fit the attribute"
                dropped.append(DroppedStatement(statement=rc.claim.statement, type="governance", reason=why,
                                                passage=rc.claim.passage, chunk=rc.claim.chunk))
            else:
                claims.append(rc)
        source.dropped = [d.model_dump() for d in dropped]
        for rc, claim in zip(claims, share_start_days([rc.claim for rc in claims], source), strict=True):
            rc.claim = claim
        # A source sent again with new content is a new version: only what it states now counts as "its own".
        again = restated(claims, self.repo.facts_about_subject) if earlier else None
        claims = link_changes(self.llm, claims, self.repo, resolver.embed_fn, source.id, again)
        mark_overlap(self.llm, claims, self.repo.facts_about_subject)
        if earlier:
            again = restated(claims, self.repo.facts_about_subject)  # now also what is restated in other words

        decisions: list[Decision] = []
        with self.repo.transaction() as tx:
            store_source(tx, parsed)
            for entity in audience.entities:
                tx.relate(Node.SOURCE, source.id, Rel.VISIBLE_TO, Node.ENTITY, entity.id)
            for rc, fact in governance:  # first: the other claims of this source are checked against them
                decisions.append(_governance_decision(rc, fact, tx.get_fact(fact.id)))
                write_decision(tx, decisions[-1], source, today)
            policy = Policy(tx)
            for rc in claims:
                proposed = tx.proposed_by_ref(rc.claim.decision_refs) if rc.claim.change_type == "approves" else []
                decision = decide(rc, tx.facts_about_subject(rc.subject_id), policy.check, source, today, proposed, again)
                if again is not None:
                    again.update(f.id for f in decision.facts)
                write_decision(tx, decision, source, today)
                decisions.append(decision)
            link_dependencies(tx, decisions)
            affected = self._affected(tx, decisions)
            opened = link_waiting_audiences(tx)
        embed_missing_facts(self.repo, resolver.embed_fn)
        report = build_report(source.id, decisions, affected, dropped, warnings, self._name_of(), self.repo.get_fact)
        report.audience = audience.report
        report.summary += opened
        report.coverage = extraction.coverage.as_dict()
        if extraction.coverage.missing:
            report.warnings.append(f"{len(extraction.coverage.missing)} sentences were not accounted for by the "
                                   "model, even when asked again: see coverage.missing")
        return report

    def _name_of(self) -> Callable[[str], str]:
        names: dict[str, str] = {}

        def name_of(entity_id: str) -> str:
            if entity_id not in names:
                entity = self.repo.get_entity(entity_id)
                names[entity_id] = entity.name if entity else entity_id
            return names[entity_id]
        return name_of

    def _warnings(self, source, earlier) -> list[str]:
        out = []
        newest = self.repo.newest_source_date(source.id)
        if source.date and newest and source.date < newest:
            out.append(f"{source.id} is dated {source.date}, older than the newest source in the graph ({newest}); "
                       "sources should arrive in date order, so later knowledge may already be recorded")
        if not source.visible_to:
            out.append(f"{source.id} names nobody in visible_to, so no reader can see what it states (default deny)")
        if earlier:
            out.append(f"{source.id} was ingested before with different content or metadata; it is processed again")
        return out

    @staticmethod
    def _affected(tx: GraphRepository, decisions: list[Decision]):
        what = {FactStatus.SUPERSEDED: "was superseded", FactStatus.ENDED: "ended"}
        closed = [(tx.get_fact(c.fact_id), what[c.status]) for d in decisions for c in d.closes]
        closed = [(f, w) for f, w in closed if f]
        exclude = {f.id for f, _ in closed} | {f.id for d in decisions for f in d.facts}
        return find_affected(tx, closed, exclude)
