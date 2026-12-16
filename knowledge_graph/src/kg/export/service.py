"""Looking at the graph as one reader: the export, the fact list and the list of what the gate dropped.
Every fact and source goes through the permission filter first (`kg.permissions`). Anything that could point to a
hidden source, such as its id, a reason or a description, is blanked or left out. So nothing that only a hidden
source said can leak. This module also has the lookups the MCP tools use: find entities, follow one kind of link,
read the history of a fact."""

import datetime as dt

from kg.export.schemas import (
    DroppedList,
    EntityItem,
    EntityListing,
    FactItem,
    FactListing,
    GraphExport,
    History,
    Neighbour,
    ReaderOut,
    Relationship,
    SourceItem,
    Walk,
)
from kg.graph.models import Entity, Source
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import FactStatus, Node, Rel
from kg.ingest.names import name_key
from kg.permissions import (
    Reader,
    VisibleFact,
    filter_facts,
    holds_any,
    resolve_reader,
    visible_source_ids,
)
from kg.query.schemas import SourceOut
from kg.query.select import in_force

# Edge properties that are plain data. Free text (a conflict's `reason` names who said what and where) is left out.
EDGE_PROPS = ("order", "since", "valid_from", "recorded_on", "confidence")


class NotAllowed(Exception):
    """The reader's role may not do this (HTTP 403)."""


class NotFound(Exception):
    """Nothing of that name is visible to the reader (HTTP 404)."""


def _fact_item(v: VisibleFact, names: dict[str, str]) -> FactItem:
    f = v.fact
    sources = [SourceOut(source_id=s.source_id, passage=s.passage, passages=list(s.passages), title=s.title, kind=s.kind, date=s.date,
                         stated_by_person=s.stated_by_person, stated_by_role=s.stated_by_role) for s in v.sources]
    return FactItem(
        id=f.id, subject=names.get(f.subject_id, f.subject_id), subject_id=f.subject_id, attribute=f.attribute,
        value=f.value, statement=f.statement, kind=f.kind, status=f.status, scope=f.scope,
        valid_from=f.valid_from, valid_from_precision=f.valid_from_precision, valid_from_phrase=f.valid_from_phrase,
        valid_to=f.valid_to, valid_to_precision=f.valid_to_precision, known_since=f.known_since,
        recorded_on=f.recorded_on, authority=f.authority, stated_by_person=f.stated_by_person,
        stated_by_role=f.stated_by_role, approval_state=f.approval_state, approval_ref=f.approval_ref,
        approval_required_from=f.approval_required_from, confidence=f.confidence, sources=sources)


def _entity_item(e: Entity, seen: set[str]) -> EntityItem:
    """A description was written from the source that created the entity: hidden source, no description."""
    hidden = {s for s in (e.created_by_source, e.changed_by_source) if s and s not in seen}
    return EntityItem(
        id=e.id, kind=e.kind, name=e.name, aliases=e.aliases, description="" if hidden else e.description,
        proposed_kind=e.proposed_kind, created_at=e.created_at,
        created_by_source=None if e.created_by_source in hidden else e.created_by_source,
        changed_at=e.changed_at, changed_by_source=None if e.changed_by_source in hidden else e.changed_by_source)


def _source_item(s: Source, seen: set[str], with_content: bool) -> SourceItem:
    return SourceItem(
        id=s.id, kind=s.kind, title=s.title, date=s.date, author=s.author, role=s.role, location=s.location,
        version=s.version, status=s.status, approved_by=s.approved_by, effective_from=s.effective_from,
        replaces=s.replaces if s.replaces in seen else None, ingested_on=s.ingested_on,
        content=s.content if with_content else None)


class Exporter:
    def __init__(self, repo: GraphRepository, admin_roles: list[str]):
        self.repo = repo
        self.admin_roles = admin_roles

    def _reader(self, role: str, location: str | None) -> tuple[Reader, ReaderOut]:
        reader = resolve_reader(self.repo, role, location)
        return reader, ReaderOut(role=role, location=location, known=reader.known)

    def export(self, role: str, location: str | None = None, include_content: bool = False) -> GraphExport:
        reader, who = self._reader(role, location)
        if not reader.known:
            return GraphExport(reader=who, entities=[], facts=[], sources=[], relationships=[])
        entities = self.repo.all_entities()
        names = {e.id: e.name for e in entities}
        visible = filter_facts(self.repo, self.repo.all_facts(), reader)
        seen = visible_source_ids(self.repo, reader)
        sources = self.repo.sources_by_id(sorted(seen), with_content=include_content)
        nodes = {Node.ENTITY: set(names), Node.FACT: {v.fact.id for v in visible}, Node.SOURCE: seen}
        return GraphExport(
            reader=who, entities=[_entity_item(e, seen) for e in entities],
            facts=[_fact_item(v, names) for v in visible],
            sources=[_source_item(s, seen, include_content) for s in sources],
            relationships=self._relationships(nodes, seen))

    def _relationships(self, nodes: dict[str, set[str]], seen: set[str]) -> list[Relationship]:
        out = []
        for r in self.repo.all_relationships():
            if r["from_id"] not in nodes.get(r["from_label"], ()) or r["to_id"] not in nodes.get(r["to_label"], ()):
                continue
            props = {k: v for k, v in r["rel"].items() if k in EDGE_PROPS}
            if r["rel"].get("source_id") in seen:
                props["source_id"] = r["rel"]["source_id"]
            out.append(Relationship(type=r["type"], from_label=r["from_label"], from_id=r["from_id"],
                                    to_label=r["to_label"], to_id=r["to_id"], properties=props))
        return out

    def _subjects(self, entity: str) -> list[str]:
        found = self.repo.get_entity(entity)
        ids = [found.id] if found else [e.id for e in self.repo.find_entities_by_key(name_key(entity))]
        if not ids:
            raise NotFound(f"no entity named {entity!r}")
        return ids

    def facts(self, role: str, location: str | None = None, entity: str | None = None,
              status: FactStatus | None = None, kind: str | None = None, as_of: dt.date | None = None) -> FactListing:
        reader, who = self._reader(role, location)
        if not reader.known:
            return FactListing(reader=who, count=0, facts=[])
        found = self.repo.facts_by_subjects(self._subjects(entity)) if entity else self.repo.all_facts()
        shown = [v for v in filter_facts(self.repo, found, reader)
                 if (status is None or v.fact.status == status) and (kind is None or v.fact.kind == kind)
                 and (as_of is None or in_force(v.fact, as_of))]
        names = {e.id: e.name for e in self.repo.all_entities()}
        items = sorted((_fact_item(v, names) for v in shown),
                       key=lambda i: (i.subject, i.attribute, i.valid_from or dt.date.min, i.id))
        return FactListing(reader=who, count=len(items), facts=items)

    def dropped(self, role: str, location: str | None, source_id: str) -> DroppedList:
        """What the relevance gate left out of a source. For admins who may also see the source itself."""
        reader, _ = self._reader(role, location)
        if not holds_any(self.repo, reader, self.admin_roles):
            raise NotAllowed(f"only {', '.join(self.admin_roles)} may read what was dropped from a source")
        if source_id not in visible_source_ids(self.repo, reader):
            raise NotFound(f"no source {source_id!r}")
        return DroppedList(source_id=source_id, dropped=self.repo.sources_by_id([source_id])[0].dropped)

    def _visible(self, reader: Reader):
        """Entities, the facts the reader may see, their sources and the node ids an edge may join."""
        entities = self.repo.all_entities()
        visible = filter_facts(self.repo, self.repo.all_facts(), reader)
        seen = visible_source_ids(self.repo, reader)
        nodes = {Node.ENTITY: {e.id for e in entities}, Node.FACT: {v.fact.id for v in visible}, Node.SOURCE: seen}
        return entities, visible, seen, nodes

    def entities(self, role: str, location: str | None = None, name: str | None = None,
                 entity_id: str | None = None) -> EntityListing:
        """Entities by id, or whose name or alias holds `name`. Names are open to every known reader."""
        reader, who = self._reader(role, location)
        if not reader.known:
            return EntityListing(reader=who, count=0, entities=[])
        seen = visible_source_ids(self.repo, reader)
        if entity_id:
            found = self.repo.get_entity(entity_id)
            if not found:
                raise NotFound(f"no entity {entity_id!r}")
            return EntityListing(reader=who, count=1, entities=[_entity_item(found, seen)])
        key = name_key(name or "")
        if not key:
            raise NotFound("give a name or an id")
        hits = [e for e in self.repo.all_entities() if any(key in name_key(n) for n in (e.name, *e.aliases))]
        hits.sort(key=lambda e: (name_key(e.name) != key, e.name, e.id))
        return EntityListing(reader=who, count=len(hits), entities=[_entity_item(e, seen) for e in hits])

    def traverse(self, role: str, location: str | None, from_id: str, relationship: str,
                 direction: str = "out") -> Walk:
        """The neighbours of an entity or fact over one relationship type, among what the reader may see.
        "in" reads the edge backwards: DEPENDS_ON in = what depends on this."""
        try:
            rel = Rel(relationship.upper())
        except ValueError:
            raise NotFound(f"unknown relationship {relationship!r}; one of {', '.join(r.value for r in Rel)}") from None
        if direction not in ("out", "in", "both"):
            raise NotFound("direction is out, in or both")
        reader, who = self._reader(role, location)
        empty = Walk(reader=who, from_id=from_id, relationship=rel.value, direction=direction, count=0, neighbours=[])
        if not reader.known:
            return empty
        entities, visible, seen, nodes = self._visible(reader)
        if from_id not in nodes[Node.ENTITY] | nodes[Node.FACT]:
            raise NotFound(f"nothing visible with id {from_id!r}")
        edges = [r for r in self._relationships(nodes, seen) if r.type == rel.value and (
            (direction != "in" and r.from_id == from_id) or (direction != "out" and r.to_id == from_id))]
        return empty.model_copy(update=dict(count=len(edges), neighbours=self._neighbours(edges, from_id, entities, visible, seen)))

    def _neighbours(self, edges: list[Relationship], origin: str, entities, visible, seen) -> list[Neighbour]:
        names = {e.id: e.name for e in entities}
        by_entity = {e.id: e for e in entities}
        by_fact = {v.fact.id: v for v in visible}
        out = []
        for r in edges:
            other, label = (r.to_id, r.to_label) if r.from_id == origin else (r.from_id, r.from_label)
            out.append(Neighbour(
                relationship=r, id=other, label=label,
                entity=_entity_item(by_entity[other], seen) if other in by_entity else None,
                fact=_fact_item(by_fact[other], names) if other in by_fact else None))
        return out

    def history(self, role: str, location: str | None, fact_id: str) -> History:
        """The line of values a fact belongs to (what it replaced, what replaced it), and what it conflicts with.
        Only facts the reader may see; a chain cut by a hidden fact stops there."""
        reader, who = self._reader(role, location)
        if not reader.known:
            return History(reader=who, fact_id=fact_id, facts=[], relationships=[], related=[])
        entities, visible, seen, nodes = self._visible(reader)
        if fact_id not in nodes[Node.FACT]:
            raise NotFound(f"no fact {fact_id!r}")
        edges = self._relationships(nodes, seen)
        replaces = [r for r in edges if r.type == Rel.REPLACES]
        chain, todo = {fact_id}, [fact_id]
        while todo:
            at = todo.pop()
            for r in replaces:
                for a, b in ((r.from_id, r.to_id), (r.to_id, r.from_id)):
                    if a == at and b not in chain:
                        chain.add(b)
                        todo.append(b)
        names = {e.id: e.name for e in entities}
        by_fact = {v.fact.id: v for v in visible}
        facts = sorted((_fact_item(by_fact[i], names) for i in chain), key=lambda f: (f.valid_from or dt.date.min, f.id))
        around = {Rel.CONFLICTS_WITH, Rel.EXCEPTION_TO, Rel.DEVIATES_FROM}
        related = [r for r in edges if r.type in around and (r.from_id in chain or r.to_id in chain)]
        return History(reader=who, fact_id=fact_id, facts=facts,
                       relationships=[r for r in replaces if r.from_id in chain and r.to_id in chain],
                       related=[n for r in related for n in self._neighbours([r], r.from_id if r.from_id in chain else r.to_id,
                                                                            entities, visible, seen)])
