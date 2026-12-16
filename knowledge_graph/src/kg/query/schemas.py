"""The HTTP shapes of POST /query and what the LLM returns when it reads a question."""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

QuestionType = Literal["current_value", "history", "whole_process", "affected", "dependencies", "list"]


class ReaderIn(BaseModel):
    role: str = Field(min_length=1)
    location: str | None = None


class QueryRequest(BaseModel):
    question: str = Field(min_length=1)
    as_of: dt.date | None = None  # default: today
    reader: ReaderIn


class SourceOut(BaseModel):
    source_id: str
    passage: str  # the first passage
    passages: list[str] = []  # every passage of this source that states the fact
    title: str = ""
    kind: str = ""
    date: dt.date | None = None
    stated_by_person: str | None = None
    stated_by_role: str | None = None


class FactOut(BaseModel):
    fact_id: str
    ref: str  # the marker the answer text uses, e.g. "F1"
    statement: str
    kind: str
    status: str
    scope: str
    valid_from: dt.date | None
    valid_from_precision: str
    valid_from_phrase: str | None
    valid_to: dt.date | None
    authority: str
    sources: list[SourceOut]


class OpenPoint(FactOut):
    note: str  # worded by code from kind and status, never by the LLM


class QueryResponse(BaseModel):
    answer: str
    as_of: dt.date
    facts: list[FactOut]
    open_points: list[OpenPoint]


class Understanding(BaseModel):
    """What the question is about, in the question's own words. The code looks the names up."""

    question_type: QuestionType
    subjects: list[str]
    attributes: list[str]
    conditions: list[str]
    locations: list[str]
    date: str | None  # a calendar date the question names, YYYY-MM-DD

    def named_date(self) -> dt.date | None:
        try:
            return dt.date.fromisoformat(self.date) if self.date else None
        except ValueError:
            return None
