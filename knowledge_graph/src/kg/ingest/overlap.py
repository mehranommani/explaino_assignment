"""How a new claim relates to the facts already at its point: it says the same in other words, it
conflicts (another value for the same thing), or it fits beside them (another case or aspect). The model reads the
wording. The code checks the numbers and decides what follows."""

import re
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from pydantic import BaseModel

from kg.graph.ids import COMPANY_WIDE, normalise_value
from kg.graph.models import Fact
from kg.graph.vocabulary import FactStatus
from kg.ingest.resolve_source import ResolvedClaim
from kg.llm.base import LLMProvider
from kg.llm.structured import complete_model

PROMPT_VERSION = "overlap-v1"
MAX_CANDIDATES = 30
WORKERS = 4
SKIP = ("approves", "ends", "proposes")
_NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")

SYSTEM = """You help maintain a knowledge base about how a company works. You get a NEW statement and numbered EXISTING statements, all filed under the same subject and property. Say for each existing statement how the new one relates to it:

- same: the new statement says what the existing one says, only worded differently, shorter, longer or in another order, with a level of detail that changes nothing a person must do or know.
- conflicts: both cannot hold at the same time because they give different values for the same thing (another time, number, amount, person, role, place, order of steps, rule). A reader of both would say one of them is wrong or outdated.
- compatible: both can hold together. It is another aspect or detail, another item of a list, another case or condition, an exception, a definition or explanation, or a statement about a related but different thing (for example the minimum of the lending location and the number each location keeps).

When unsure between same and compatible answer compatible. Answer conflicts only when both really cannot be true together. Give one answer per existing statement, by its number."""


class Relation(BaseModel):
    n: int
    relation: Literal["same", "conflicts", "compatible"]


class Relations(BaseModel):
    relations: list[Relation]


def _parts(key: str) -> set[str]:
    return set(key.split("|")) - {COMPANY_WIDE}


def _numbers(text: str) -> set[str]:
    """Which numbers are named, not how often: "ten minutes" in the sentence and "10 minutes" as the value name 10
    once, a sentence and a value in digits name it twice."""
    return {n.replace(",", ".") for n in _NUMBER.findall(text)}


def candidates(rc: ResolvedClaim, point: list[Fact]) -> list[Fact]:
    """Valid facts at the claim's point, at its scope or a wider one, whose value is not the claim's value."""
    c = rc.claim
    if c.change_type in SKIP:
        return []
    out = []
    for f in point:
        if f.subject_id != rc.subject_id or f.attribute != rc.attribute or f.status != FactStatus.VALID:
            continue
        if not _parts(f.scope_key) <= _parts(rc.scope_key):
            continue
        if normalise_value(f.value, f.value_type) == normalise_value(c.value, c.value_type):
            return []  # the value is there already: nothing to judge
        out.append(f)
    return out[:MAX_CANDIDATES]


CROSS_NOTE = ("\n\nThe EXISTING statements come from all over the knowledge base and may be filed under other names than the NEW one. "
              "Judge by meaning only. The NEW statement changes a value: an existing statement conflicts only if it states the old "
              "value of the very thing the NEW statement changes. Another value for the same thing that applies from a later date "
              "replaces the earlier one, even if the existing statement names its own start date: answer conflicts. A statement about "
              "another case, place or condition is compatible.")


def relations(llm: LLMProvider, rc: ResolvedClaim, found: list[Fact], across: bool = False) -> dict[str, str]:
    """fact id -> same / conflicts / compatible, as far as the model answered with a usable number."""
    lines = [f"{i}. {f.statement} (value: {f.value})" for i, f in enumerate(found, 1)]
    prop = "" if across else f"\n  property: {rc.attribute}; value: {rc.claim.value}"
    user = f"NEW: {rc.claim.statement}{prop}\nEXISTING:\n" + "\n".join(lines)
    out = complete_model(llm, "resolve", [{"role": "system", "content": SYSTEM + (CROSS_NOTE if across else "")},
                                          {"role": "user", "content": user}], Relations)
    mine = _numbers(f"{rc.claim.value} {rc.claim.statement}")
    verdict = {}
    for r in out.relations:
        if not 1 <= r.n <= len(found):
            continue
        f = found[r.n - 1]
        theirs = _numbers(f"{f.value} {f.statement}")
        if r.relation == "same" and mine and theirs and mine != theirs:  # 17:30 is never 17:00
            continue
        verdict[f.id] = r.relation
    return verdict


def _ask(llm: LLMProvider, rc: ResolvedClaim, found: list[Fact]) -> tuple[frozenset[str], frozenset[str]]:
    verdict = relations(llm, rc, found)
    same = frozenset(i for i, r in verdict.items() if r == "same")
    return same, frozenset(i for i, r in verdict.items() if r == "compatible")


def mark_overlap(llm: LLMProvider, claims: list[ResolvedClaim], facts_about) -> None:
    """Sets `same_as` and `compatible_with` on the claims. `facts_about(subject_id)` reads the graph as it is
    before the source is written: what one source says about itself is never judged here."""
    todo = []
    cache: dict[str, list[Fact]] = {}
    for rc in claims:
        point = cache.setdefault(rc.subject_id, facts_about(rc.subject_id))
        if found := candidates(rc, point):
            todo.append((rc, found))
    with ThreadPoolExecutor(WORKERS) as pool:
        for (rc, _), (same, compatible) in zip(todo, pool.map(lambda t: _ask(llm, *t), todo), strict=True):
            rc.same_as, rc.compatible_with = same - rc.conflicts_with, compatible - rc.conflicts_with
