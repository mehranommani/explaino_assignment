"""Matches everything an extraction names: subjects, places, speakers, entities, relations and
attributes. Writes the entities and their plain links, and returns claims that are ready for the decision step."""

from dataclasses import dataclass, field

from kg.graph.ids import scope_key
from kg.graph.models import Source
from kg.graph.vocabulary import Kind, Node, Rel
from kg.ingest.lexicon import ROLE_ATTRIBUTES
from kg.ingest.names import is_company_wide, kind_slug, normalise_attribute, split_role
from kg.ingest.people import hold_role, register_source_people
from kg.ingest.resolve import Mention, Resolver
from kg.ingest.schemas import Claim, DroppedStatement, ExtractionResult, Relation

# Kinds a relation fixes on its ends, whatever the model called them.
RELATION_KINDS = {Rel.HAS_ROLE: (Kind.PERSON, Kind.ROLE), Rel.MEMBER_OF: (Kind.ROLE, Kind.GROUP), Rel.APPLIES_AT: (None, Kind.LOCATION)}
OWNER_KINDS = {Kind.ROLE, Kind.GROUP}  # who is responsible for something: a role or a department, never a thing


@dataclass
class ResolvedClaim:
    claim: Claim
    subject_id: str
    attribute: str
    location_id: str | None
    condition_ids: list[str]
    scope_key: str
    scope: str  # readable label, e.g. "Hamburg · port container orders"
    speaker_person_id: str | None
    speaker_role_id: str | None
    authority_role_id: str | None = None  # whose authority counts: the approver of an approved document, else the speaker
    speaker_location_id: str | None = None
    same_as: frozenset[str] = frozenset()  # facts that already say the same in other words (overlap)
    compatible_with: frozenset[str] = frozenset()  # facts that can hold beside the claim: not a change, not a dispute
    conflicts_with: frozenset[str] = frozenset()  # facts already judged to state the old value (relink); the overlap judge does not overrule it


@dataclass
class ResolvedSource:
    claims: list[ResolvedClaim] = field(default_factory=list)
    relations_written: int = 0
    entities_created: list[str] = field(default_factory=list)
    dropped: list[DroppedStatement] = field(default_factory=list)


def states_structure(source: Source) -> bool:
    """Which group a role belongs to decides what it may read, so it is taken only from sources that set how the
    company is organised: approved documents and decision notes. An interview or e-mail is one person's view."""
    return (source.status or "").casefold() == "approved" or kind_slug(source.kind) == Kind.DECISION_NOTE


def role_claims_to_relations(claims: list[Claim]) -> tuple[list[Claim], list[Relation]]:
    """"Aylin · role = Dispatch Team Lead" is who holds a role, not a fact to track."""
    kept, relations = [], []
    for c in claims:
        if kind_slug(c.subject_kind) == Kind.PERSON and normalise_attribute(c.attribute) in ROLE_ATTRIBUTES:
            relations.append(Relation(from_name=c.subject_name, from_kind=Kind.PERSON, relation=Rel.HAS_ROLE,
                                      to_name=split_role(c.value)[0], to_kind=Kind.ROLE, order=None,
                                      passage=c.passage, chunk=c.chunk))
        else:
            kept.append(c)
    return kept, relations


def _rel_kinds(r: Relation) -> tuple[str, str]:
    from_kind, to_kind = RELATION_KINDS.get(r.relation, (None, None))
    return from_kind or r.from_kind, to_kind or r.to_kind


def resolve_extraction(resolver: Resolver, source: Source, result: ExtractionResult) -> ResolvedSource:
    people = register_source_people(resolver, source)
    claims, role_relations = role_claims_to_relations(result.claims)
    relations = [r for r in [*result.relations, *role_relations]
                 if not (r.relation == Rel.APPLIES_AT and is_company_wide(r.to_name))
                 and not (r.relation == Rel.OWNED_BY and kind_slug(r.to_kind) not in OWNER_KINDS)]
    out = ResolvedSource()
    if not states_structure(source):
        out.dropped = [DroppedStatement(statement=f"{r.from_name} {r.relation} {r.to_name}", type="relation",
                                        reason="membership of a group is read from source metadata, approved "
                                        "documents and decision notes only", passage=r.passage, chunk=r.chunk)
                       for r in relations if r.relation == Rel.MEMBER_OF]
        relations = [r for r in relations if r.relation != Rel.MEMBER_OF]
    described = {e.name.casefold(): e for e in result.entities}

    mentions: list[Mention] = []
    for e in result.entities:
        mentions.append(Mention(e.name, e.kind, e.description, tuple(e.aliases)))
    for r in relations:
        fk, tk = _rel_kinds(r)
        mentions += [Mention(r.from_name, fk, context=r.passage), Mention(r.to_name, tk, context=r.passage)]
    for c in claims:
        d = described.get(c.subject_name.casefold())
        mentions.append(Mention(c.subject_name, c.subject_kind, d.description if d else "",
                                tuple(d.aliases) if d else (), context=c.passage))
        if not is_company_wide(c.where):
            mentions.append(Mention(c.where, Kind.LOCATION, context=c.passage))
        mentions += [Mention(w, Kind.CONDITION, context=c.passage) for w in c.for_what if w.strip()]
        if c.speaker_person:
            mentions.append(Mention(c.speaker_person, Kind.PERSON, context="speaker"))
        if c.speaker_role:
            mentions.append(Mention(split_role(c.speaker_role)[0], Kind.ROLE, context="speaker"))
    found = resolver.resolve(mentions, source)

    def ent(name: str, kind: str):
        return found[Mention(name, kind).ref]

    for r in relations:
        fk, tk = _rel_kinds(r)
        a, b = ent(r.from_name, fk), ent(r.to_name, tk)
        if a.id == b.id:
            continue
        if r.relation == Rel.HAS_ROLE:
            hold_role(resolver, a, b, source)
        else:
            props = {"order": r.order} if r.relation == "PART_OF" and r.order is not None else {}
            if r.relation == Rel.MEMBER_OF:
                props = {"source_id": source.id}
            resolver.repo.relate(Node.ENTITY, a.id, r.relation, Node.ENTITY, b.id, **props)
        if r.relation in (Rel.HAS_ROLE, Rel.OWNED_BY):
            resolver.ensure_company_role(b, source)
        out.relations_written += 1

    attrs = resolver.resolve_attributes(
        [(ent(c.subject_name, c.subject_kind).id, c.subject_name, c.attribute) for c in claims])
    for c in claims:
        subject = ent(c.subject_name, c.subject_kind)
        location = None if is_company_wide(c.where) else ent(c.where, Kind.LOCATION)
        conditions = [ent(w, Kind.CONDITION) for w in c.for_what if w.strip()]
        key = scope_key(location.id if location else None, [x.id for x in conditions])
        label = " · ".join([location.name if location else "company-wide", *(x.name for x in conditions)])
        person = ent(c.speaker_person, Kind.PERSON) if c.speaker_person else people.author
        role = (ent(split_role(c.speaker_role)[0], Kind.ROLE) if c.speaker_role else people.role)
        approved = (source.status or "").casefold() == "approved" and people.approver_role
        authority = people.approver_role if approved else role
        out.claims.append(ResolvedClaim(
            claim=c, subject_id=subject.id, attribute=attrs[(subject.id, c.attribute)],
            location_id=location.id if location else None, condition_ids=[x.id for x in conditions],
            scope_key=key, scope=label, speaker_person_id=person.id if person else None,
            speaker_role_id=role.id if role else None,
            authority_role_id=authority.id if authority else None,
            speaker_location_id=people.location.id if people.location else None))
    out.entities_created = list(resolver.created)
    return out
