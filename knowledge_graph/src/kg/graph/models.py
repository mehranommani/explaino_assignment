"""Typed nodes, field for field as in data-model.md."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

FactKind = Literal["rule", "practice"]
Status = Literal["valid", "superseded", "disputed", "proposed", "ended"]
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


class Fact(BaseModel):
    id: str
    kind: FactKind
    statement: str
    attribute: str
    value: str
    value_type: str = "text"
    scope: str = "company-wide"
    status: Status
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
