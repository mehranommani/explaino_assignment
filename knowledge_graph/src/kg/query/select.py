"""Steps 4 to 6 of a query, pure code with no LLM: time, scope, sort. The input is already
permission-filtered (ADR 0017); what is not here cannot reach the answer.

- Time: a rule is in force on a day if that day is inside its validity window. `later` holds rules that
  start after the day, so "not known for that date" can say when the knowledge starts (ADR 0010, 0011).
- Scope (ADR 0007): a fact applies if its location is one the question is about. A more specific fact on
  the same point overrides a general one (a location exception over the company rule); a conditional
  exception overrides it only when the question names the condition, otherwise both are shown.
- Sort: rule + in force -> answer; disputed, proposed and practice -> open points (ADR 0005)."""

import datetime as dt
from dataclasses import dataclass, field

from kg.graph.ids import COMPANY_WIDE
from kg.graph.models import Fact
from kg.graph.vocabulary import FactStatus, Kind
from kg.permissions import VisibleFact

IN_FORCE_STATUSES = {FactStatus.VALID, FactStatus.SUPERSEDED, FactStatus.ENDED}
OPEN_STATUSES = {FactStatus.DISPUTED, FactStatus.PROPOSED}
_LOCATION_PREFIX = f"ent:{Kind.LOCATION}:"


@dataclass(frozen=True)
class Scope:
    where: frozenset[str] = frozenset()  # location ids the question is about; empty = company-wide facts only
    named: frozenset[str] = frozenset()  # condition ids the question names


@dataclass
class Selection:
    answer: list[VisibleFact] = field(default_factory=list)  # rules in force on the day
    later: list[VisibleFact] = field(default_factory=list)  # per point the first rule that starts after it
    open_points: list[VisibleFact] = field(default_factory=list)


def parts(fact: Fact) -> tuple[frozenset[str], frozenset[str]]:
    """(location ids, condition ids) of a fact's scope."""
    ids = set(fact.scope_key.split("|")) - {COMPANY_WIDE}
    where = frozenset(i for i in ids if i.startswith(_LOCATION_PREFIX))
    return where, frozenset(ids - where)


def starts(fact: Fact) -> dt.date | None:
    return fact.valid_from or fact.known_since


def in_force(fact: Fact, day: dt.date) -> bool:
    begin = starts(fact)
    return (begin is None or begin <= day) and (fact.valid_to is None or fact.valid_to >= day)


def applies(fact: Fact, scope: Scope) -> bool:
    return parts(fact)[0] <= scope.where


def overrides(g: Fact, f: Fact, scope: Scope) -> bool:
    """g is a more specific form of the same point as f: at least f's place and conditions, and every
    extra condition is one the question names."""
    (lg, cg), (lf, cf) = parts(g), parts(f)
    return (g.subject_id, g.attribute) == (f.subject_id, f.attribute) and lg >= lf and cg >= cf \
        and (lg, cg) != (lf, cf) and (cg - cf) <= scope.named


def _order(v: VisibleFact, order: dict[str, int]):
    f = v.fact
    where, cond = parts(f)
    return (order.get(f.subject_id, 0), f.subject_id, f.attribute, len(where) + len(cond), f.scope_key,
            starts(f) or dt.date.min, f.id)


def _next_start(rules: list[VisibleFact], day: dt.date) -> dict[tuple, VisibleFact]:
    """Per point (subject, attribute, scope) the rule that starts first after the day, whatever its status now."""
    nearest: dict[tuple, VisibleFact] = {}
    for v in sorted((v for v in rules if (s := starts(v.fact)) and s > day), key=lambda v: starts(v.fact)):
        nearest.setdefault((v.fact.subject_id, v.fact.attribute, v.fact.scope_key), v)
    return nearest


def known_by(v: VisibleFact, day: dt.date) -> bool:
    """A change counts as known on a day if one of the sources the reader sees for it is dated by then."""
    dates = [s.date for s in v.sources if s.date]
    return not dates or min(dates) <= day


def select(facts: list[VisibleFact], day: dt.date, scope: Scope, history: bool = False,
           order: dict[str, int] | None = None) -> Selection:
    """`order` ranks subjects (the steps of a process) for whole-process answers; `history` ignores the day."""
    order = order or {}
    fits = [v for v in facts if applies(v.fact, scope)]
    rules = [v for v in fits if v.fact.kind == "rule" and v.fact.status in IN_FORCE_STATUSES]
    if history:
        answer, later = rules, []
    else:
        current = [v for v in rules if in_force(v.fact, day)]
        answer = [v for v in current if not any(overrides(o.fact, v.fact, scope) for o in current if o is not v)]
        # A change decided after the day is no news for that day; where nothing holds yet it still says when it starts.
        later = [v for v in _next_start(rules, day).values() if known_by(v, day) or not answer]
    open_points = [v for v in fits if v.fact.status in OPEN_STATUSES
                   or (v.fact.kind == "practice" and v.fact.status in IN_FORCE_STATUSES and in_force(v.fact, day))]
    return Selection(*(sorted(x, key=lambda v: _order(v, order)) for x in (answer, later, open_points)))
