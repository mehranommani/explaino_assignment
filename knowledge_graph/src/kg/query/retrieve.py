"""Steps 2 and 3 of a query: find the facts, then the permission filter (ADR 0017). Everything that
leaves this module has passed `filter_facts`. Facts reached over relationships are filtered again, and
the walk starts from visible facts only, so a restricted fact cannot leak through what depends on it.
Names are looked up read-only; no LLM decides what a reader may see."""

from dataclasses import dataclass, field

from kg.graph.models import Entity, Fact
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import FactStatus, Kind, Node, Rel
from kg.ingest.affected import find_affected
from kg.ingest.judge import judge_attributes
from kg.ingest.names import (
    attribute_tokens,
    is_company_wide,
    kind_slug,
    name_key,
    normalise_attribute,
)
from kg.ingest.resolve import Resolver
from kg.llm.base import LLMProvider
from kg.permissions import Reader, VisibleFact, filter_facts
from kg.query.schemas import Understanding
from kg.query.select import OPEN_STATUSES, Scope

DEPTH = 4  # levels of PART_OF followed down a process
SEMANTIC_POOL = 80  # facts nearest to the question by meaning, before the permission filter
SEMANTIC_KEEP = 30  # of those, the visible rules that are kept
SEMANTIC_KEEP_OPEN = 20  # and, apart from them, the practices and unsettled claims: what a rule is set against
SEMANTIC_MIN = 0.5  # the index scores (1 + cosine) / 2, so 0.5 only leaves out facts that point the other way
IN_FORCE = (FactStatus.VALID, FactStatus.SUPERSEDED, FactStatus.ENDED)


@dataclass
class Retrieved:
    facts: list[VisibleFact]  # permission-filtered; time, scope and sort come next
    scope: Scope
    order: dict[str, int] = field(default_factory=dict)  # subject id -> position, for whole-process answers
    not_found: list[str] = field(default_factory=list)  # names in the question the graph does not know
    linked: set[str] = field(default_factory=set)  # fact ids found by following links, not about the asked thing itself


def _process_order(repo: GraphRepository, roots: list[str]) -> dict[str, int]:
    """The processes and, below them, their steps in order."""
    order: dict[str, int] = {}

    def visit(entity_id: str, depth: int) -> None:
        if entity_id in order or depth > DEPTH:
            return
        order[entity_id] = len(order)
        kids = [k for k in repo.traverse(Node.ENTITY, entity_id, Rel.PART_OF, "in") if k["label"] == Node.ENTITY]
        for kid in sorted(kids, key=lambda k: (k["rel"].get("order") is None, k["rel"].get("order") or 0, k["id"])):
            visit(kid["id"], depth + 1)

    for root in roots:
        visit(root, 0)
    return order


def _narrow(llm: LLMProvider, visible: list[VisibleFact], wanted: list[str], label: str) -> list[VisibleFact]:
    """Keep the rules and claims whose attribute is one the question asks for (all of them if none matches).
    A practice of the subject stays whatever its attribute: "the freeze slips on Mondays" touches "when is
    the freeze" though it names another attribute. Only attribute names of visible facts reach the judge."""
    available = sorted({v.fact.attribute for v in visible if v.fact.kind != "practice"})
    keep: set[str] = set()
    unmatched = []
    for w in wanted:
        hit = next((a for a in available if normalise_attribute(a) == normalise_attribute(w)
                    or attribute_tokens(a) == attribute_tokens(w)), None)
        if hit:
            keep.add(hit)
        else:
            unmatched.append(w)
    if unmatched and available:
        keep |= {m for m in judge_attributes(llm, [(label, w, available) for w in unmatched]) if m}
    return [v for v in visible if v.fact.kind == "practice" or v.fact.attribute in keep] if keep else visible


def _reach(repo: GraphRepository, targets: list[Fact], dependencies: bool) -> list[Fact]:
    """Facts that depend on the targets (what a change touches) and, for dependency questions, what they depend on."""
    entity_ids: list[str] = []
    reached: dict[str, Fact] = {}
    for hit in find_affected(repo, [(f, "changes") for f in targets], exclude={f.id for f in targets}):
        if hit.node == Node.FACT:
            if fact := repo.get_fact(hit.id):
                reached[fact.id] = fact
        else:
            entity_ids.append(hit.id)
    if dependencies:
        for f in targets:
            for n in repo.traverse(Node.FACT, f.id, Rel.DEPENDS_ON, "out"):
                if n["label"] == Node.FACT and (fact := repo.get_fact(n["id"])):
                    reached[fact.id] = fact
                elif n["label"] == Node.ENTITY:
                    entity_ids.append(n["id"])
    reached |= {f.id: f for f in repo.facts_by_subjects(entity_ids)}
    return list(reached.values())


def _by_meaning(repo: GraphRepository, resolver: Resolver, question: str, reader: Reader,
                have: set[str]) -> list[VisibleFact]:
    """Facts whose sentence is close in meaning to the question. Names in a question rarely match the entity a
    fact was filed under, so this finds what the name lookup misses. The permission filter comes first."""
    near = [f for f, score in repo.similar_facts(resolver.embed_fn([question])[0], SEMANTIC_POOL)
            if score >= SEMANTIC_MIN and f.id not in have]
    visible = filter_facts(repo, near, reader)
    unsettled = [v for v in visible if v.fact.kind == "practice" or v.fact.status in OPEN_STATUSES]
    settled = [v for v in visible if v not in unsettled]
    return settled[:SEMANTIC_KEEP] + unsettled[:SEMANTIC_KEEP_OPEN]


def _as_sites(repo: GraphRepository, places: list[Entity], names: list[str]) -> list[Entity]:
    """"Hamburg warehouse" may resolve to stray entities such as "Hamburg location" or just "warehouse". A place is
    a site only if a source names it as its location; a name that contains a site's name stands for that site, any
    other ("warehouse") is no site at all."""
    sites = {name_key(n): n for n in repo.source_locations() if not is_company_wide(n)}
    keys = [name_key(e.name) for e in places] + [name_key(n) for n in names]
    out: dict[str, Entity] = {}
    for key in keys:
        site = key if key in sites else next((k for k in sites if k in key.split("-")), None)
        for hit in repo.find_entities_by_key(site) if site else []:
            if kind_slug(hit.kind) == Kind.LOCATION:
                out.setdefault(hit.id, hit)
                break
    return list(out.values())


def _reader_location(repo: GraphRepository, reader: Reader) -> set[str]:
    if not reader.location or is_company_wide(reader.location):
        return set()
    return {e.id for e in repo.find_entities_by_key(name_key(reader.location)) if kind_slug(e.kind) == Kind.LOCATION}


def retrieve(repo: GraphRepository, resolver: Resolver, u: Understanding, reader: Reader, question: str) -> Retrieved:
    hits_of = {name: resolver.lookup(name, question)
               for name in dict.fromkeys([*u.subjects, *u.conditions, *u.locations])}
    found = {e.id: e for hits in hits_of.values() for e in hits}
    not_found = [name for name, hits in hits_of.items() if not hits]
    # What a name is follows from the entity it resolves to, not from the list the LLM put it in.
    place_or_condition = (Kind.LOCATION, Kind.CONDITION)
    places = [e for e in found.values() if kind_slug(e.kind) == Kind.LOCATION]
    locations = _as_sites(repo, places, u.locations)
    conditions = [e for e in found.values() if kind_slug(e.kind) == Kind.CONDITION]
    subjects = [e for e in found.values() if kind_slug(e.kind) not in place_or_condition]
    # a named place that is no site ("warehouse") leaves the reader's own site in place; an unknown one names nothing
    where = {e.id for e in locations} or (_reader_location(repo, reader) if not u.locations or places else set())
    scope = Scope(frozenset(where), frozenset(e.id for e in conditions))

    order: dict[str, int] = {}
    ids = [e.id for e in subjects]
    if u.question_type == "whole_process":
        order = _process_order(repo, ids)
        ids = list(order)
    seeds = {f.id: f for f in repo.facts_by_subjects(ids)} if ids else {}
    asked_about_scope = any(kind_slug(e.kind) in place_or_condition for n in u.subjects for e in hits_of[n])
    if not u.subjects or u.question_type == "list" or asked_about_scope:
        seeds |= {f.id: f for f in repo.facts_scoped_to([e.id for e in (*conditions, *locations)])}

    visible = filter_facts(repo, list(seeds.values()), reader)
    if u.attributes and u.question_type != "whole_process" and subjects:
        visible = _narrow(resolver.llm, visible, u.attributes, ", ".join(e.name for e in subjects))
    visible += _by_meaning(repo, resolver, question, reader, {v.fact.id for v in visible})
    linked: set[str] = set()
    if u.question_type in ("affected", "dependencies"):
        targets = [v.fact for v in visible if v.fact.status in IN_FORCE]
        have = {v.fact.id for v in visible}
        reached = filter_facts(repo, [f for f in _reach(repo, targets, u.question_type == "dependencies")
                                      if f.id not in have], reader)
        visible += reached
        linked = {v.fact.id for v in reached}
    return Retrieved(visible, scope, order, not_found, linked)
