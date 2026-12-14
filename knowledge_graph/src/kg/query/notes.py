"""The wording of open points and dates, made by code from kind, status and date precision. The
model never words what is disputed, pending or only practice, so it cannot be given as the rule."""

import datetime as dt

from kg.graph.models import Fact
from kg.graph.vocabulary import FactStatus


def _by(fact: Fact) -> str:
    who = ", ".join(x for x in (fact.stated_by_person, fact.stated_by_role) if x)
    return f" (stated by {who})" if who else ""


def open_point_note(fact: Fact) -> str:
    if fact.status == FactStatus.DISPUTED:
        return f"Disputed claim{_by(fact)}: not the rule; the valid rule stays in force."
    if fact.status == FactStatus.PROPOSED:
        who = f" by {fact.approval_required_from}" if fact.approval_required_from else ""
        ref = f" ({fact.approval_ref})" if fact.approval_ref else ""
        return f"Pending{ref}: not in force until approved{who}."
    return f"Practice{_by(fact)}: how work is done, not the rule."


def _day(day: dt.date, precision: str) -> str:
    if precision == "month":
        return f"{day:%B %Y}"
    return str(day.year) if precision == "year" else day.isoformat()


def validity(fact: Fact) -> str:
    """"since 2026-05-04", "since April 2026 (the exact day is not known)", "until 2026-05-03"."""
    if fact.valid_from:
        text = f"since {_day(fact.valid_from, fact.valid_from_precision)}"
        if fact.valid_from_precision in ("month", "year"):
            text += " (the exact day is not known)"
    elif fact.known_since:
        text = f"start not known; known to hold since {fact.known_since.isoformat()}"
    else:
        text = "start not known"
    if fact.valid_to:
        text += f", until {_day(fact.valid_to, fact.valid_to_precision)}"
    return text
