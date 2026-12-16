"""The one permission filter that every read goes through: query, export and MCP. The default is
deny. It is decided in code from the graph; the model never takes part.

A reader is a role. It may see a source if the role, or a group it belongs to, is listed in the source's
`visible_to`. A fact is visible if at least one of its sources is. Only visible sources and passages leave this
module, and anything that came from a hidden source (who said it, why it counts) is blanked. The reader's location
plays no part."""

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from kg.graph.models import Entity, Fact
from kg.graph.vocabulary import Kind
from kg.ingest.names import kind_slug, name_key


class Graph(Protocol):
    def find_entities_by_key(self, key: str) -> list[Entity]: ...
    def group_ids_of(self, entity_id: str) -> list[str]: ...
    def fact_sources(self, fact_ids: list[str]) -> list[dict]: ...
    def source_audiences(self) -> dict[str, list[str]]: ...


@dataclass(frozen=True)
class Reader:
    role: str  # as asked
    location: str | None = None  # as asked; used for scope, never for permission
    role_id: str | None = None  # None: not a known role of the company, so nothing is visible
    allowed: frozenset[str] = frozenset()  # the role and every group it belongs to

    @property
    def known(self) -> bool:
        return self.role_id is not None


@dataclass(frozen=True)
class SourceRef:
    source_id: str
    title: str
    kind: str
    date: date | None
    passage: str  # the first passage
    stated_by_person: str | None
    stated_by_role: str | None
    confidence: float | None
    passages: tuple[str, ...] = ()  # every distinct passage of this source that states the fact


@dataclass
class VisibleFact:
    fact: Fact  # `visible_to` is emptied: it names audiences of sources the reader may not know about
    sources: list[SourceRef] = field(default_factory=list)  # visible sources only, never empty


def allowed_groups(graph: Graph, role_id: str) -> frozenset[str]:
    """The role and the groups it is a member of, directly or through other groups."""
    seen, todo = {role_id}, [role_id]
    while todo:
        for group in graph.group_ids_of(todo.pop()):
            if group not in seen:
                seen.add(group)
                todo.append(group)
    return frozenset(seen)


AUDIENCE_KINDS = frozenset({Kind.ROLE, Kind.GROUP})


@dataclass(frozen=True)
class AudienceMatch:
    entity: Entity | None  # None: no access is granted through this name
    matched_by: str  # exact | alias | ambiguous | unresolved


def match_audience(graph: Graph, name: str, kinds: frozenset[str] = AUDIENCE_KINDS) -> AudienceMatch:
    """The one lookup from a name to a role or group, used when a source names its audience and when a reader asks.
    By own name or alias only, never by meaning: a near name ("Dispatcher" for "Dispatch Team Lead") must not share
    access. A role beats a group (a reader is a role), an own name beats an alias, and two candidates left means no
    match."""
    key = name_key(name)
    found = [e for e in graph.find_entities_by_key(key) if kind_slug(e.kind) in kinds] if key else []
    found = [e for e in found if kind_slug(e.kind) == Kind.ROLE] or found
    own = [e for e in found if name_key(e.name) == key]
    pool = own or found
    if not pool:
        return AudienceMatch(None, "unresolved")
    if len({e.id for e in pool}) > 1:
        return AudienceMatch(None, "ambiguous")
    return AudienceMatch(pool[0], "exact" if own else "alias")


def resolve_reader(graph: Graph, role: str, location: str | None = None) -> Reader:
    """The role by name or alias, with the same lookup as a source's audience. Unknown or ambiguous names get no
    access."""
    match = match_audience(graph, role, frozenset({Kind.ROLE}))
    if match.entity is None:
        return Reader(role, location)
    return Reader(role, location, match.entity.id, allowed_groups(graph, match.entity.id))


def _ref(row: dict) -> SourceRef:
    rel = row["rel"]
    passage = rel.get("passage") or ""
    return SourceRef(row["source_id"], row.get("title") or "", row.get("kind") or "", row.get("date"),
                     passage, rel.get("stated_by_person"), rel.get("stated_by_role"),
                     rel.get("confidence"), tuple(rel.get("passages") or ([passage] if passage else [])))


def visible_sources(graph: Graph, reader: Reader, fact_ids: list[str]) -> dict[str, list[SourceRef]]:
    """fact id -> the sources of that fact the reader may see."""
    if not reader.known or not fact_ids:
        return {}
    out: dict[str, list[SourceRef]] = {}
    for row in graph.fact_sources(fact_ids):
        if reader.allowed & set(row["audience"]):
            out.setdefault(row["fact_id"], []).append(_ref(row))
    return out


def filter_facts(graph: Graph, facts: list[Fact], reader: Reader) -> list[VisibleFact]:
    """The facts the reader may see, each with its visible sources only. Order is kept."""
    visible = visible_sources(graph, reader, [f.id for f in facts])
    out = []
    for fact in facts:
        sources = visible.get(fact.id)
        if not sources:
            continue
        shown = {s.source_id for s in sources}
        blanked = {"visible_to": []}
        if fact.origin_source not in shown:  # the statement that set status and authority is hidden
            blanked |= {"authority": "", "stated_by_person": None, "stated_by_role": None, "origin_source": None}
        out.append(VisibleFact(fact.model_copy(update=blanked), sources))
    return out


def visible_source_ids(graph: Graph, reader: Reader) -> set[str]:
    """Every source the reader may see, whether or not a fact cites it."""
    if not reader.known:
        return set()
    return {sid for sid, audience in graph.source_audiences().items() if reader.allowed & set(audience)}


def holds_any(graph: Graph, reader: Reader, names: list[str]) -> bool:
    """The reader's role is one of these roles, or belongs to one of these groups, with the same lookup as
    `visible_to`. Names that match nothing, or more than one entity, grant nothing."""
    wanted = {m.entity.id for n in names if (m := match_audience(graph, n)).entity}
    return reader.known and bool(reader.allowed & wanted)
