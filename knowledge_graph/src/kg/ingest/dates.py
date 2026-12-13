"""Dates of a claim (ADR 0010, 0011): which date starts its validity, how precise it is, and
how far to trust it. Pure functions, no I/O."""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from kg.graph.models import Source
from kg.ingest.schemas import Claim

_DATE = re.compile(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$")
FUTURE_OK = {"changes", "ends", "approves", "proposes"}  # a decision may name a day after it is recorded


@dataclass(frozen=True)
class Dates:
    valid_from: date | None
    precision: str  # day | month | year | unknown
    phrase: str | None
    known_since: date | None  # set when the start is unknown: known to hold at the latest from here
    authoritative: bool  # named by a decision or a document, not just described


def parse_stated(text: str | None) -> tuple[date | None, str]:
    """"2026-05-04" -> day, "2026-04" -> first day of the month, "2026" -> first day of the year."""
    m = _DATE.match((text or "").strip())
    if not m:
        return None, "unknown"
    year, month, day = int(m[1]), int(m[2] or 1), int(m[3] or 1)
    try:
        return date(year, month, day), "day" if m[3] else "month" if m[2] else "year"
    except ValueError:
        return None, "unknown"


def resolve_dates(claim: Claim, source: Source) -> Dates:
    """valid_from: a day named in a decision > the source's effective date > a date the statement names."""
    stated, precision = parse_stated(claim.proposed_valid_from)
    if stated and source.date and stated > source.date and claim.change_type not in FUTURE_OK:
        stated, precision = None, "unknown"  # "since" lies in the future: the model got it wrong
    if stated and claim.decision_refs and precision == "day":
        return Dates(stated, "day", claim.date_phrase, None, True)
    if source.effective_from:
        return Dates(source.effective_from, "day", claim.date_phrase, None, True)
    if stated:
        return Dates(stated, precision, claim.date_phrase, None, False)
    return Dates(None, "unknown", claim.date_phrase, source.date, False)


def day_before(day: date) -> date:
    return day - timedelta(days=1)
