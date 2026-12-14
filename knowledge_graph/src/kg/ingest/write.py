"""Applies the decisions to the graph. The repository passed in is the open transaction of one
source, so a failure anywhere leaves nothing of that source behind."""

from datetime import date

from kg.graph.ids import entity_id
from kg.graph.models import Entity, Fact, Source
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import FactStatus, Node, Rel
from kg.ingest.decide import Decision
from kg.ingest.names import attribute_tokens, name_key
from kg.ingest.policy import reference_kind
from kg.ingest.resolve_source import ResolvedClaim


def _with_audience(f: Fact, source: Source) -> Fact:
    """A fact is visible to whoever may see at least one of its sources."""
    return f.model_copy(update={"visible_to": sorted({*f.visible_to, *source.visible_to})})


def _scope_links(repo: GraphRepository, f: Fact, rc: ResolvedClaim) -> None:
    repo.relate(Node.FACT, f.id, Rel.ABOUT, Node.ENTITY, rc.subject_id)
    if rc.location_id:
        repo.relate(Node.FACT, f.id, Rel.APPLIES_AT, Node.ENTITY, rc.location_id)
    for condition_id in rc.condition_ids:
        repo.relate(Node.FACT, f.id, Rel.APPLIES_TO, Node.ENTITY, condition_id)


def _stated_in(repo: GraphRepository, fact_id: str, rc: ResolvedClaim, source: Source, today: date) -> None:
    c = rc.claim
    repo.relate(Node.FACT, fact_id, Rel.STATED_IN, Node.SOURCE, source.id, passage=c.passage,
                stated_by_person=c.speaker_person, stated_by_role=c.speaker_role, confidence=c.confidence,
                recorded_on=today)


def _based_on(repo: GraphRepository, fact_id: str, ref: str, source: Source, today: date) -> None:
    kind = reference_kind(ref)
    if kind is None:
        return
    entity = Entity(id=entity_id(kind, ref), kind=kind, name=ref.strip(), created_at=today,
                    created_by_source=source.id)
    repo.upsert_entity(entity)
    repo.relate(Node.FACT, fact_id, Rel.BASED_ON, Node.ENTITY, entity.id)


def write_decision(repo: GraphRepository, d: Decision, source: Source, today: date) -> None:
    rc = d.rc
    for f in d.facts:
        fresh = repo.get_fact(f.id) is None
        repo.upsert_fact(_with_audience(f, source))
        if fresh:  # an approved proposal already has its scope links
            _scope_links(repo, f, rc)
        _stated_in(repo, f.id, rc, source, today)
        for ref in d.based_on:
            _based_on(repo, f.id, ref, source, today)
    if d.confirms:
        repo.upsert_fact(_with_audience(d.confirms, source))
        _stated_in(repo, d.confirms.id, rc, source, today)
    for closing in d.closes:
        repo.close_fact(closing.fact_id, closing.status, closing.valid_to)
    starts = {f.id: f.valid_from for f in d.facts}
    for link in d.links:
        props = {Rel.REPLACES: {"valid_from": starts.get(link.from_id)},
                 Rel.CONFLICTS_WITH: {"reason": d.reason}}.get(link.rel, {})
        repo.relate(Node.FACT, link.from_id, link.rel, Node.FACT, link.to_id, **props)


def _depends_on(repo: GraphRepository, f: Fact, text: str) -> None:
    """"Subject: attribute" -> the facts it follows from, else the subject itself."""
    subject, _, attribute = text.rpartition(":")
    if not subject:
        subject, attribute = attribute, ""
    found = repo.find_entities_by_key(name_key(subject))
    if not found:
        return
    target, want = found[0], attribute_tokens(attribute)
    live = (FactStatus.VALID, FactStatus.PROPOSED)
    facts = [g for g in repo.facts_about_subject(target.id) if g.status in live and g.id != f.id]
    same = [g for g in facts if want and (want <= attribute_tokens(g.attribute) or attribute_tokens(g.attribute) <= want)]
    for g in same:
        repo.relate(Node.FACT, f.id, Rel.DEPENDS_ON, Node.FACT, g.id)
    if not same and target.id != f.subject_id:
        repo.relate(Node.FACT, f.id, Rel.DEPENDS_ON, Node.ENTITY, target.id)


def link_dependencies(repo: GraphRepository, decisions: list[Decision]) -> None:
    """After all claims of a source are written, so a fact may depend on one stated later in it."""
    for d in decisions:
        for f in d.facts:
            for text in d.rc.claim.depends_on:
                _depends_on(repo, f, text)
