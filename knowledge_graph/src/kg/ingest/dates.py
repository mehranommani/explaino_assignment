"""Dates of a claim: which date starts its validity, how exact it is (day, month, ...) and how
much to trust it. Plain functions, no I/O."""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from kg.graph.models import Source
from kg.ingest.names import name_key
from kg.ingest.schemas import Claim

_DATE = re.compile(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$")
FUTURE_OK = {"changes", "ends", "approves", "proposes"}  # a decision may name a day after it is recorded
# A rule stated "from 4 May" in an interview of 21 April starts then; only a practice cannot start in the future.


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
    future_ok = claim.change_type in FUTURE_OK or (claim.kind == "rule" and claim.change_type == "states")
    if stated and source.date and stated > source.date and not future_ok:
        stated, precision = None, "unknown"  # a practice "since" a day that has not come: the model got it wrong
    if stated and claim.decision_refs and precision == "day":
        return Dates(stated, "day", claim.date_phrase, None, True)
    if source.effective_from:
        return Dates(source.effective_from, "day", claim.date_phrase, None, True)
    if stated:
        return Dates(stated, precision, claim.date_phrase, None, False)
    return Dates(None, "unknown", claim.date_phrase, source.date, False)


def share_start_days(claims: list[Claim], source: Source) -> list[Claim]:
    """A rule written without a day, or with "now" (the source's own day), takes the start day that another claim in the
    same source gives for the same attribute and value. One decision said twice starts once, even if the entities are
    named differently."""
    named: dict[tuple[str, str], Claim] = {}
    for c in claims:
        day, precision = parse_stated(c.proposed_valid_from)
        if day and precision == "day" and source.date and day > source.date:
            named.setdefault((name_key(c.attribute), name_key(c.value)), c)
    now = source.date.isoformat() if source.date else None
    out = []
    for c in claims:
        donor = named.get((name_key(c.attribute), name_key(c.value)))
        undated = not c.proposed_valid_from or c.proposed_valid_from == now
        if donor and donor is not c and c.kind == "rule" and undated and c.change_type in ("states", "changes"):
            c = c.model_copy(update={"proposed_valid_from": donor.proposed_valid_from,
                                     "decision_refs": c.decision_refs or donor.decision_refs})
        out.append(c)
    return out


def day_before(day: date) -> date:
    return day - timedelta(days=1)
