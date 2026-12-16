"""Problem 3 with the real model, on an invented company: someone who repeats a rule, in their own words and from
their own site, confirms it; only a different value disputes it. Needs an empty graph (it writes and wipes it).
Run: pytest -m e2e tests/e2e/test_repeat_e2e.py"""

from datetime import date

import pytest

from kg.config import get_settings
from kg.graph.repository import GraphRepository
from kg.ingest import pipeline as pipeline_module
from kg.ingest.decide import Action
from kg.ingest.parse import from_markdown
from kg.ingest.pipeline import Ingestor
from kg.llm.factory import build_provider

pytestmark = pytest.mark.e2e

RULES = """---
source_id: ZZ-E2E-DOC
type: process_document
title: Daily operations
date: 2026-01-15
location: company-wide
author: Ann Author
role: Process Manager
status: approved
approved_by: Bea Boss (Head of Operations)
effective_from: 2026-02-01
visible_to: all employees
---
# 4 The operating day

The first departures are at 06:00.

A regional tour has at most 8 stops.

The driver is at the dock 10 minutes before the loading slot starts.

Returns are back at the depot by 16:00.
"""

REPEATS = """---
source_id: ZZ-E2E-INT
type: interview_transcript
title: A driver's day in Kiel
date: 2026-03-10
location: Kiel
interviewee: Yan Driver
role: Truck Driver
interviewer: Ann Author (Process Manager)
visible_to: all employees
---
Ann Author: Walk me through your morning here in Kiel.

Yan Driver: Here in Kiel the first departures are at 06:00, same as everywhere. I have to be at the dock ten
minutes before my slot starts, that's the rule.

Ann Author: And on the road?

Yan Driver: A regional run has a maximum of eight stops. And the returns have to be back at the depot by four in
the afternoon, so 16:00.

Ann Author: Anything that is different in Kiel?

Yan Driver: Honestly, I think the rule should say twenty minutes at the dock, not ten.
"""


@pytest.fixture
def ingest(driver):  # noqa: F811 - the session driver fixture of the integration tests
    with driver.session() as s:
        if s.run("MATCH (n) RETURN count(n) AS c").single()["c"]:
            pytest.skip("needs an empty graph: it writes an invented company and wipes the graph again")
    seen = []
    decide = pipeline_module.decide

    def spy(rc, *args, **kw):
        d = decide(rc, *args, **kw)
        seen.append(d)
        return d

    pipeline_module.decide = spy
    ingestor = Ingestor(GraphRepository(driver), build_provider(get_settings()), today=lambda: date(2026, 6, 1))
    try:
        yield ingestor, seen
    finally:
        pipeline_module.decide = decide
        with driver.session() as s:
            s.run("MATCH (n) DETACH DELETE n").consume()


def test_repeats_in_other_words_and_from_one_site_confirm_and_only_a_new_value_is_not_accepted(ingest):
    ingestor, seen = ingest
    ingestor.ingest(from_markdown(RULES))
    seen.clear()
    ingestor.ingest(from_markdown(REPEATS))
    for d in seen:
        print(f"{d.action:10} {d.rc.claim.statement} | {d.rc.attribute} = {d.rc.claim.value} @ {d.rc.scope_key}")
    by_value = {d.rc.claim.value: d for d in seen if d.rc.claim.kind == "rule" or d.action == Action.CONFIRMED}
    wrong = [f"{d.rc.claim.statement} -> {d.action}: {d.reason}" for d in seen
             if d.action == Action.DISPUTED and "20" not in d.rc.claim.value]
    assert not wrong, "a repeat was taken for a dispute:\n" + "\n".join(wrong)
    confirmed = [d for d in seen if d.action == Action.CONFIRMED]
    assert len(confirmed) >= 4, [f"{d.rc.claim.statement} -> {d.action}" for d in seen]
    proposal = [d for v, d in by_value.items() if "20" in v]
    assert all(d.action in (Action.DISPUTED, Action.PENDING, Action.ADDED) for d in proposal)
