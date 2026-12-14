"""Step 7 of a query: the LLM writes the answer from the numbered facts it is given and nothing else.
It sees only permission-filtered rules in force (or starting later); open points are worded by code
and appended by the service, so a disputed, pending or practice item can never be stated as the rule.
A post-check in code keeps the answer honest: every marker is a given fact, at least one is cited, and
no time of day appears that no fact contains. One retry, then a plain listing of the facts."""

import datetime as dt
import re
from dataclasses import dataclass

from pydantic import BaseModel

from kg.llm.base import LLMError, LLMProvider
from kg.llm.structured import complete_model
from kg.permissions import VisibleFact
from kg.query.notes import validity

PROMPT_VERSION = "answer-v2"

SYSTEM = """You answer an employee's question about how their company works, using ONLY the numbered FACTS you are given. Each fact has a marker such as [F1].

Rules:
- Every statement in your answer rests on facts and ends with the marker(s) of the facts it rests on, for example "The tour plan is frozen at 17:00 [F2]." Use only markers that appear in FACTS. Never add anything that is not in FACTS: no times, numbers, names, reasons or advice of your own.
- Say only what a fact line says. Do not explain, interpret or draw conclusions: not why something is so, not what follows from it, and nothing about the time before a fact starts.
- Say where and for what a fact applies when it is not company-wide (its scope), and since when it applies. Give dates exactly as the fact line gives them; say that the exact day is not known only where the line says so.
- If facts differ by scope, give each one with its scope: the general fact and the exceptions that apply to the reader.
- A fact marked NOT YET IN FORCE starts after the date asked about, so it is not the answer for that date. If other facts apply on that date, answer with them and add that a change follows, with its start date. If no fact applies on that date, say that it is not known for that date and from when the knowledge starts.
- For a history question, give the values in order with their dates. For a whole process, follow the order of the facts.
- Answer in the language of the question: briefly, in plain sentences, no headings.
- If FACTS do not answer the question, set answerable to false and leave answer empty."""

_MARKERS = re.compile(r"\[([^\]]*F\d+[^\]]*)\]")
_TIME = re.compile(r"\b(\d{1,2}):(\d{2})\b")


class Draft(BaseModel):
    answerable: bool
    answer: str


@dataclass(frozen=True)
class Shown:
    ref: str  # "F1": how the answer text points at the fact
    item: VisibleFact
    later: bool = False  # starts after the date asked about
    linked: bool = False  # found by following a link from the thing asked about


def line(s: Shown, day: dt.date) -> str:
    f = s.item.fact
    text = f"[{s.ref}] {f.statement} | scope: {f.scope} | {validity(f)} | {f.kind}, {f.status}"
    text += f" | NOT YET IN FORCE on {day.isoformat()}" if s.later else ""
    return text + (" | LINKED" if s.linked else "")


def _times(text: str) -> set[str]:
    return {f"{int(h):02d}:{m}" for h, m in _TIME.findall(text)}


def check(text: str, shown: list[Shown]) -> tuple[str | None, list[str]]:
    """(what is wrong or None, the refs the text cites)."""
    given = {s.ref for s in shown}
    used = list(dict.fromkeys(r for group in _MARKERS.findall(text) for r in re.findall(r"F\d+", group)))
    if stray := [r for r in used if r not in given]:
        return f"it cites {', '.join(stray)}, which are not in FACTS", used
    if not used:
        return "no statement cites a fact", used
    known = _times(" ".join(f"{s.item.fact.statement} {s.item.fact.value} {s.item.fact.scope}" for s in shown))
    if invented := sorted(_times(text) - known):
        return f"it names the time {', '.join(invented)}, which no fact contains", used
    return None, used


def listing(shown: list[Shown], day: dt.date) -> str:
    """Plain, templated answer: the facts as they are."""
    now = [s for s in shown if not s.later]
    later = [s for s in shown if s.later]
    out = []
    for s in now:
        f = s.item.fact
        out.append(f"- {f.statement} (scope: {f.scope}; {validity(f)}) [{s.ref}]")
    for s in later:
        f = s.item.fact
        out.append(f"- Not yet in force on {day.isoformat()}: {f.statement} (scope: {f.scope}; {validity(f)}) [{s.ref}]")
    head = "Not known for that date. What the material holds:" if not now else "What the material says:"
    return "\n".join([head, *out])


def write_answer(llm: LLMProvider, question: str, context: str, shown: list[Shown],
                 day: dt.date) -> tuple[str | None, list[str]]:
    """(answer text, refs it cites). (None, []) when the facts do not answer the question."""
    user = f"{context}\n\nQuestion: {question}\n\nFACTS:\n" + "\n".join(line(s, day) for s in shown)
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    for _ in range(2):
        try:
            draft = complete_model(llm, "answer", messages, Draft)
        except LLMError:
            break
        if not draft.answerable:
            return None, []
        problem, used = check(draft.answer, shown)
        if problem is None:
            return draft.answer, used
        messages += [{"role": "assistant", "content": draft.answer},
                     {"role": "user", "content": f"Rejected: {problem}. Answer again, using only FACTS and their markers."}]
    return listing(shown, day), [s.ref for s in shown]
