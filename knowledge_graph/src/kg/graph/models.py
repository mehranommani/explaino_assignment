"""Typed nodes: entities, facts and sources with their fields."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from kg.graph.vocabulary import FactStatus

FactKind = Literal["rule", "practice"]
Precision = Literal["day", "month", "year", "unknown"]
ApprovalState = Literal["not_required", "pending", "approved", "rejected"]


class Entity(BaseModel):
    id: str
    kind: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    description: str = ""
    created_at: dt.date | None = None
    created_by_source: str | None = None
    changed_at: dt.date | None = None
    changed_by_source: str | None = None
    embedding: list[float] | None = None
    keys: list[str] = Field(default_factory=list)  # lookup keys of name + aliases, derived
    proposed_kind: str | None = None  # kind the extractor suggested, waiting for approval (kind is `thing`)

    @model_validator(mode="after")
    def _derive_keys(self):
        from kg.ingest.names import name_key

        self.keys = sorted({k for k in (name_key(n) for n in [self.name, *self.aliases]) if k})
        return self


class Fact(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str
    kind: FactKind
    statement: str
    attribute: str
    value: str
    value_type: str = "text"
    subject_id: str = ""
    origin_source: str | None = None  # the source whose statement created the fact; authority and stated_by come from it
    scope: str = "company-wide"
    scope_key: str = "company-wide"
    status: FactStatus
    valid_from: dt.date | None = None
    valid_from_precision: Precision = "unknown"
    valid_from_phrase: str | None = None
    valid_to: dt.date | None = None
    valid_to_precision: Precision = "unknown"
    known_since: dt.date | None = None
    recorded_on: dt.date
    stated_by_person: str | None = None
    stated_by_role: str | None = None
    authority: str = ""
    authority_rule: str | None = None
    approval_required_from: str | None = None
    approval_state: ApprovalState = "not_required"
    approval_ref: str | None = None
    confidence: float = 1.0
    visible_to: list[str] = Field(default_factory=list)


class Source(BaseModel):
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
    replaces: str | None = None
    visible_to: list[str] = Field(default_factory=list)
    ingested_on: dt.datetime | None = None
    content: str = ""
    content_hash: str = ""
    dropped: list[dict] = Field(default_factory=list)  # stored as a JSON string
    extra: dict = Field(default_factory=dict)  # other metadata fields as given; JSON string too
