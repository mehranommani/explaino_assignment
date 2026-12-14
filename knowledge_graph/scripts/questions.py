"""The test questions (`test_questions.json`) and how a response to one is checked.

A question has `id`, `question`, `reader` (`role`, optional `location`), optional `as_of`, `expected` (what a
person should find in the answer) and `checks`. A check value is a list of strings that must all be found,
case-insensitive; "a|b" means a or b. Keys:

- `answer_has`, `answer_lacks`: the answer text.
- `facts_have`, `facts_lack`: the statements of the facts cited as the answer.
- `sources_have`, `sources_lack`: source ids behind the cited facts and the open points.
- `open_points_have`, `open_points_lack`: statement, note and source ids of the open points.
- `anywhere_lack`: the whole response, for what a reader must never get.
- `not_known` (true): the answer says it is not known. `no_open_points` (true). `min_facts` (number)."""

import json
from pathlib import Path

QUESTIONS = Path(__file__).with_name("test_questions.json")


def load() -> list[dict]:
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))


def _found(text: str, option: str) -> bool:
    return any(alt.strip().lower() in text.lower() for alt in option.split("|"))


def _missing(text: str, options: list[str]) -> list[str]:
    return [o for o in options if not _found(text, o)]


def _present(text: str, options: list[str]) -> list[str]:
    return [o for o in options if _found(text, o)]


def check(question: dict, response: dict) -> list[str]:
    """What is wrong with the response; an empty list means the question passed."""
    c = question.get("checks", {})
    answer = response["answer"]
    facts = " ".join(f["statement"] for f in response["facts"])
    sources = " ".join(s["source_id"] for f in [*response["facts"], *response["open_points"]] for s in f["sources"])
    points = " ".join(" ".join([p["statement"], p["note"], *(s["source_id"] for s in p["sources"])])
                      for p in response["open_points"])
    everything = json.dumps(response, ensure_ascii=False)
    problems = []
    for key, text in (("answer_has", answer), ("facts_have", facts), ("sources_have", sources),
                      ("open_points_have", points)):
        problems += [f"{key}: {o!r} not found" for o in _missing(text, c.get(key, []))]
    for key, text in (("answer_lacks", answer), ("facts_lack", facts), ("sources_lack", sources),
                      ("open_points_lack", points), ("anywhere_lack", everything)):
        problems += [f"{key}: {o!r} is there" for o in _present(text, c.get(key, []))]
    if c.get("not_known") and not answer.lower().startswith("not known"):
        problems.append("not_known: the answer does not say so")
    if c.get("no_open_points") and response["open_points"]:
        problems.append(f"no_open_points: {len(response['open_points'])} found")
    if len(response["facts"]) < c.get("min_facts", 0):
        problems.append(f"min_facts: {len(response['facts'])} < {c['min_facts']}")
    return problems
