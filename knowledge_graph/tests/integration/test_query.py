"""POST /query logic against Neo4j. The world is made up and written by the real ingest pipeline with
scripted extraction; the LLM of the query is scripted too: it "understands" what a test tells it and
"answers" by repeating the facts it was given, so what the tests check is what the code did before and
after it: permission, time, scope, sort, post-check. Real-model answers are checked in KG-13."""

import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from kg.api import create_app
from kg.graph.repository import GraphRepository
from kg.ingest.pipeline import Ingestor
from kg.ingest.schemas import ExtractionResult
from kg.llm.base import LLMError
from kg.llm.fake import FakeProvider
from kg.query.schemas import QueryRequest, ReaderIn
from kg.query.service import NOT_KNOWN, Querier
from tests.integration.query_world import (
    BERLIN,
    CUSTOMS,
    CUTOFF_NAME,
    DRIVER,
    FREEZE,
    HAMBURG,
    PORT,
)
from tests.integration.scripted import CHIEF, CR_REF, TODAY, P

pytestmark = pytest.mark.integration


class Model:
    """The scripted LLM of a query: what a question is about is told by the test; an answer repeats the facts."""

    def __init__(self):
        self.plans: dict[str, dict] = {}
        self.prompts: list[str] = []
        self.fail = False

    def __call__(self, task, messages, schema):
        if self.fail:
            raise LLMError("down")
        text = messages[-1]["content"]
        self.prompts.append(text)
        if task == "understand":
            return self.plans[text.removeprefix("Question: ")]
        if task == "resolve":  # a name or an attribute the graph does not know: the judge picks nothing
            return {"matches": [], "reason": ""} if "matches" in schema["properties"] else {"decisions": []}
        facts = re.findall(r"^\[(F\d+)\] (.*?) \|", text, re.M)
        return {"answerable": bool(facts), "answer": " ".join(f"{s} [{r}]" for r, s in facts)}


@pytest.fixture(autouse=True)
def no_retrieval_by_meaning(monkeypatch):
    """These tests check what names, permission, time and scope do; meaning is tried on the real sources."""
    monkeypatch.setattr("kg.query.retrieve.SEMANTIC_MIN", 1.1)


@pytest.fixture
def ask(world, repo):
    model = Model()
    querier = Querier(repo, FakeProvider(json_reply=model), today=lambda: TODAY)

    def ask(question, role=DRIVER, location=None, as_of=None, qtype="current_value", subjects=(FREEZE,),
            attributes=("freeze time",), conditions=(), locations=()):
        model.plans[question] = dict(question_type=qtype, subjects=list(subjects), attributes=list(attributes),
                                     conditions=list(conditions), locations=list(locations), date=None)
        return querier.ask(QueryRequest(question=question, as_of=as_of, reader=ReaderIn(role=role, location=location)))

    ask.model = model
    return ask


def values(response):
    return [f.statement.rsplit(" ", 1)[-1] for f in response.facts]


def test_the_current_value_comes_with_scope_dates_status_and_sources(ask):  # Q1, T-TIME-03, T-ANS-02
    r = ask("When is the tour plan frozen?")
    assert values(r) == ["17:00"] and r.as_of == TODAY
    f = r.facts[0]
    assert (f.status, f.kind, f.scope, f.valid_from) == ("valid", "rule", "company-wide", date(2026, 5, 4))
    assert [s.source_id for s in f.sources] == ["ZZ-TEST-HEAD"] and f.sources[0].passage and f.authority
    assert "17:00 [F1]" in r.answer and f.ref == "F1"


def test_an_earlier_date_gives_the_old_value_and_names_the_change_that_follows(ask):  # T-TIME-02, P5
    r = ask("When was the tour plan frozen?", as_of=date(2026, 4, 25))
    assert values(r) == ["17:30", "17:00"] and [f.status for f in r.facts] == ["superseded", "valid"]
    assert r.facts[0].valid_to == date(2026, 5, 3)
    assert any(line.endswith("NOT YET IN FORCE on 2026-04-25") and "17:00" in line for line in ask.model.prompts[-1].splitlines())


def test_before_anything_was_known_the_answer_is_not_known_with_the_start(ask):  # T-TIME-08
    r = ask("When was the tour plan frozen?", as_of=date(2026, 1, 1))
    assert r.answer.startswith("Not known for that date.") and "since 2026-03-01" in r.answer
    assert not any("FACTS:" in p for p in ask.model.prompts)  # nothing held on that day: no LLM answer


def test_history_lists_every_valid_or_superseded_value_in_order(ask):  # Q3, T-TIME-04
    r = ask("How did the freeze time change?", qtype="history", role=CHIEF)
    assert values(r) == ["17:30", "17:00"] and [f.valid_from for f in r.facts] == [date(2026, 3, 1), date(2026, 5, 4)]


def test_disputed_and_pending_claims_are_open_points_for_who_may_see_them(ask):  # Q4, T-ANS-05, T-PERM-01, T-PERM-03
    r = ask("When is the tour plan frozen?", role=CHIEF)
    assert values(r) == ["17:00"] and all(f.status == "valid" and f.kind == "rule" for f in r.facts)
    points = {p.status: p for p in r.open_points}
    assert set(points) == {"disputed", "proposed", "valid"}
    assert points["disputed"].note.startswith("Disputed claim") and "16:30" not in points["disputed"].statement
    assert points["proposed"].note == f"Pending ({CR_REF}): not in force until approved." and "16:30" in points["proposed"].statement
    assert points["valid"].kind == "practice" and points["valid"].note.startswith("Practice")
    assert "17:30" not in " ".join(f.statement for f in r.facts)
    assert r.answer.count("Open points, not part of the answer:") == 1


def test_a_driver_gets_no_trace_of_what_is_restricted_to_the_chief(ask):  # T-PERM-02, T-PERM-04, T-PERM-05
    r = ask("When is the tour plan frozen?")
    shown = r.model_dump_json() + " ".join(ask.model.prompts)
    for secret in ("ZZ-TEST-CR", "ZZ-TEST-DRV", "ZZ-TEST-SEC", CR_REF, "16:30", "Disputed", "Pending"):
        assert secret not in shown
    assert [p.kind for p in r.open_points] == ["practice"] and r.open_points[0].sources[0].source_id == "ZZ-TEST-PRAC"


def test_a_practice_is_worded_as_practice_and_never_as_the_rule(ask):  # T-KIND-04
    r = ask("When is the tour plan frozen?")
    assert all("slips" not in f.statement for f in r.facts)
    assert r.open_points[0].note == f"Practice (stated by {P}Dora, {DRIVER}): how work is done, not the rule."
    assert "not the rule" in r.answer


def test_what_only_a_practice_can_answer_is_said_to_be_no_rule(ask):  # T-KIND-05, T-TIME-14
    r = ask("How is a customs hold handled?", subjects=[CUSTOMS], attributes=["handling"])
    assert r.facts == [] and r.answer.startswith("There is no valid rule on this.")
    assert [p.kind for p in r.open_points] == ["practice"] and "flags the container orange" in r.answer
    assert ask("How is a customs hold handled?", as_of=date(2025, 6, 1), subjects=[CUSTOMS],
               attributes=["handling"]).answer == NOT_KNOWN  # not known before the practice was first heard of


def test_a_reader_at_the_location_gets_the_company_rule_and_the_exception(ask):  # T-SCOPE-01, T-SCOPE-02
    kw = dict(subjects=[CUTOFF_NAME], attributes=["cut-off time"])
    hamburg = ask("What is the order cut-off?", location=HAMBURG, **kw)
    assert values(hamburg) == ["15:00", "12:00"] and hamburg.facts[1].scope == f"{HAMBURG} · {PORT}"
    assert values(ask("What is the order cut-off?", location=BERLIN, **kw)) == ["15:00"]
    assert values(ask("What is the order cut-off?", **kw)) == ["15:00"]


def test_naming_the_condition_gives_the_exception_alone_and_another_site_does_not_get_it(ask):  # T-SCOPE-03
    kw = dict(subjects=[CUTOFF_NAME], attributes=["cut-off time"], conditions=[PORT])
    assert values(ask("Cut-off for port orders?", location=HAMBURG, **kw)) == ["12:00"]
    assert values(ask("Cut-off for port orders?", location=BERLIN, **kw)) == ["15:00"]


def test_a_question_that_names_another_location_is_answered_for_it(ask):  # Q2
    r = ask("What is the cut-off in Hamburg?", location=BERLIN, subjects=[CUTOFF_NAME], attributes=["cut-off time"],
            locations=[HAMBURG])
    assert values(r) == ["15:00", "12:00"]


def test_all_rules_of_a_condition_are_listed(ask):  # T-SCOPE-07
    r = ask("Which rules apply to port orders?", qtype="list", location=HAMBURG, subjects=[], attributes=[],
            conditions=[PORT])
    assert values(r) == ["12:00"]
    assert ask("Which rules apply to port orders?", qtype="list", location=BERLIN, subjects=[], attributes=[],
               conditions=[PORT]).answer == NOT_KNOWN


def test_a_process_is_read_end_to_end_in_step_order(ask):  # Q5, T-ANS-03
    r = ask("Describe route planning", qtype="whole_process", subjects=[P + "Route planning"], attributes=[])
    assert [f.statement for f in r.facts] == ["The tour plan is frozen at 17:00", "The loading list goes out at the freeze"]


def test_what_a_change_touches_is_built_from_facts_the_reader_may_see(ask):  # Q5, T-PERM-06
    kw = dict(qtype="affected")
    driver = ask("Who is affected by the freeze change?", **kw)
    assert "The loading list goes out at the freeze" in {f.statement for f in driver.facts}
    assert "secret" not in driver.model_dump_json().lower() and not any("secret" in p.lower() for p in ask.model.prompts)
    chief = ask("Who is affected by the freeze change?", role=CHIEF, **kw)
    assert "The secret plan starts at the freeze" in {f.statement for f in chief.facts}


def test_a_thing_the_material_does_not_hold_is_not_known_and_no_answer_is_written(ask):  # Q7, T-ANS-01
    r = ask("What is the fuel budget?", subjects=[P + "Fuel budget"], attributes=["budget"], role=CHIEF)
    assert r.answer == NOT_KNOWN and r.facts == [] and r.open_points == []
    assert not any("FACTS:" in p for p in ask.model.prompts)


def test_a_role_the_company_does_not_have_sees_nothing_and_costs_no_llm_call(ask):  # T-PERM-10
    r = ask("When is the tour plan frozen?", role=P + "Customer")
    assert r.answer == NOT_KNOWN and r.facts == [] and ask.model.prompts == []


def test_the_same_question_is_answered_differently_for_two_readers(ask):  # Q8
    driver, chief = ask("When is the tour plan frozen?"), ask("When is the tour plan frozen?", role=CHIEF)
    assert values(driver) == values(chief) == ["17:00"]
    assert len(driver.open_points) == 1 and len(chief.open_points) == 3


@pytest.fixture
def client(world, driver):
    model = Model()
    model.plans["When is the tour plan frozen?"] = dict(question_type="current_value", subjects=[FREEZE],
                                                        attributes=["freeze time"], conditions=[], locations=[], date=None)

    def make(d):
        return Ingestor(GraphRepository(d), FakeProvider(json_reply=model), today=lambda: TODAY,
                        extract=lambda parsed: ExtractionResult(claims=[]))

    with TestClient(create_app(make)) as c:
        c.model = model
        yield c


def test_post_query_returns_the_assignments_shape(client):
    r = client.post("/query", json={"question": "When is the tour plan frozen?", "reader": {"role": DRIVER, "location": BERLIN}})
    assert r.status_code == 200
    data = r.json()
    assert set(data) == {"answer", "as_of", "facts", "open_points"} and data["as_of"] == str(TODAY)
    fact = data["facts"][0]
    assert {"fact_id", "statement", "status", "scope", "valid_from", "valid_to", "sources"} <= set(fact)
    assert fact["sources"][0].keys() >= {"source_id", "passage"}
    again = client.post("/query", json={"question": "When is the tour plan frozen?", "as_of": "2026-04-25", "reader": {"role": DRIVER}})
    assert again.json()["as_of"] == "2026-04-25" and again.json()["facts"][0]["status"] == "superseded"


def test_post_query_rejects_bad_input_and_reports_a_model_failure(client):
    assert client.post("/query", json={"question": "x"}).status_code == 422
    assert client.post("/query", json={"question": "", "reader": {"role": "r"}}).status_code == 422
    assert client.post("/query", json={"question": "x", "as_of": "soon", "reader": {"role": "r"}}).status_code == 422
    client.model.fail = True
    r = client.post("/query", json={"question": "When is the tour plan frozen?", "reader": {"role": DRIVER}})
    assert r.status_code == 502
