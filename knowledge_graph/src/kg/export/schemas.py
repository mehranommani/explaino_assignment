"""The HTTP shapes of the graph export, the fact listing and the dropped list."""

import datetime as dt

from pydantic import BaseModel, Field

from kg.query.schemas import SourceOut


class ReaderOut(BaseModel):
    role: str
    location: str | None = None
    known: bool  # false: not a role of the company, so nothing is shown


class EntityItem(BaseModel):
    id: str
    kind: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    description: str = ""
    proposed_kind: str | None = None
    created_at: dt.date | None = None
    created_by_source: str | None = None  # empty when that source is hidden from the reader
    changed_at: dt.date | None = None
    changed_by_source: str | None = None


class SourceItem(BaseModel):
    id: str
    kind: str
    title: str = ""
    date: dt.date | None = None
    author: str | None = None
    role: str | None = None
    location: str | None = None
    version: str | None = None
    status: str | None = None
    approved_by: str | None = None
    effective_from: dt.date | None = None
    replaces: str | None = None  # empty when the replaced source is hidden from the reader
    ingested_on: dt.datetime | None = None
    content: str | None = None  # only with include_content=true


class FactItem(BaseModel):
    id: str
    subject: str
    subject_id: str
    attribute: str
    value: str
    statement: str
    kind: str
    status: str
    scope: str
    valid_from: dt.date | None
    valid_from_precision: str
    valid_from_phrase: str | None
    valid_to: dt.date | None
    valid_to_precision: str
    known_since: dt.date | None
    recorded_on: dt.date
    authority: str
    stated_by_person: str | None
    stated_by_role: str | None
    approval_state: str
    approval_ref: str | None
    approval_required_from: str | None
    confidence: float
    sources: list[SourceOut]  # the sources the reader may see, never empty


class Relationship(BaseModel):
    type: str
    from_label: str
    from_id: str
    to_label: str
    to_id: str
    properties: dict = Field(default_factory=dict)


class GraphExport(BaseModel):
    reader: ReaderOut
    entities: list[EntityItem]
    facts: list[FactItem]
    sources: list[SourceItem]
    relationships: list[Relationship]


class FactListing(BaseModel):
    reader: ReaderOut
    count: int
    facts: list[FactItem]


class DroppedList(BaseModel):
    source_id: str
    dropped: list[dict]


class EntityListing(BaseModel):
    reader: ReaderOut
    count: int
    entities: list[EntityItem]


class Neighbour(BaseModel):
    relationship: Relationship
    id: str  # the node at the other end
    label: str
    entity: EntityItem | None = None
    fact: FactItem | None = None


class Walk(BaseModel):
    reader: ReaderOut
    from_id: str
    relationship: str
    direction: str
    count: int
    neighbours: list[Neighbour]


class History(BaseModel):
    reader: ReaderOut
    fact_id: str
    facts: list[FactItem]  # the line of values this fact belongs to, oldest first
    relationships: list[Relationship]
    related: list[Neighbour]  # facts it conflicts with, is an exception to or deviates from
