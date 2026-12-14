"""Looking at the graph as a reader: the export, the fact listing and the relevance gate's dropped list.
Everything a reader gets comes through `kg.permissions` (ADR 0017): facts through `filter_facts`, sources
through `visible_source_ids`. What can name a hidden source (an id, a free-text reason, a description)
is blanked or left out, so the export holds nothing that only a hidden source said (ADR 0019)."""

import datetime as dt

from kg.export.schemas import (
    DroppedList,
    EntityItem,
    FactItem,
    FactListing,
    GraphExport,
    ReaderOut,
    Relationship,
    SourceItem,
)
from kg.graph.models import Entity, Source
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import FactStatus, Node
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
    sources = [SourceOut(source_id=s.source_id, passage=s.passage, title=s.title, kind=s.kind, date=s.date,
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
