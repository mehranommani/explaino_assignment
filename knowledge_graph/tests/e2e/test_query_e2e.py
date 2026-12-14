"""Real LLM for both query steps (understand, answer) over the made-up company of query_world.py:
natural questions, a few cents. The graph is written by scripted extraction, so only the query side is
tested. Names in the question differ from the stored ones ("tour plan" for "ZZ Test Tour freeze"), so the
real name lookup and judge run too."""

import re

import pytest

from kg.config import get_settings
from kg.llm.azure_openai import AzureOpenAIProvider
from kg.query.schemas import QueryRequest, ReaderIn
from kg.query.service import NOT_KNOWN, Querier
from tests.integration.query_world import BERLIN, DRIVER, HAMBURG
from tests.integration.scripted import CHIEF, CR_REF, TODAY

pytestmark = pytest.mark.e2e
DAY_OF_CHANGE = re.compile(r"2026-05-04|4(th)? May 2026|May 4(th)?, 2026|04\.05\.2026")


@pytest.fixture
def ask(world, repo):
    querier = Querier(repo, AzureOpenAIProvider(get_settings()), today=lambda: TODAY)

    def ask(question, role=DRIVER, location=None, as_of=None):
        return querier.ask(QueryRequest(question=question, as_of=as_of, reader=ReaderIn(role=role, location=location)))

    return ask


def test_a_driver_gets_the_current_rule_with_its_date_and_nothing_restricted(ask):  # Q1, Q4, Q8, T-PERM-04
    r = ask("When is the tour plan frozen?", location=BERLIN)
    assert "17:00" in r.answer and DAY_OF_CHANGE.search(r.answer) and "[F" in r.answer
    assert [f.status for f in r.facts] == ["valid"] and "17:00" in r.facts[0].statement
    shown = r.model_dump_json()
    for secret in ("16:30", CR_REF, "ZZ-TEST-CR", "ZZ-TEST-DRV", "Disputed", "Pending", "secret"):
        assert secret not in shown
    assert [p.kind for p in r.open_points] == ["practice"] and "not the rule" in r.open_points[0].note


def test_the_chief_sees_the_pending_and_disputed_claims_named_as_such(ask):  # Q4, T-PERM-01, T-ANS-05
    r = ask("When is the tour plan frozen?", role=CHIEF)
    assert "17:00" in r.answer and all(f.status == "valid" for f in r.facts)
    assert {p.status for p in r.open_points} == {"disputed", "proposed", "valid"}
    assert "Open points, not part of the answer" in r.answer and "Pending" in r.answer and "Disputed" in r.answer


def test_history_and_an_earlier_date(ask):  # Q3, T-TIME-02, T-TIME-04
    history = ask("How did the freeze time of the tour plan change over time?")
    assert "17:30" in history.answer and "17:00" in history.answer and len(history.facts) == 2
    earlier = ask("When was the tour plan frozen?", as_of="2026-04-25")
    assert "17:30" in earlier.answer and earlier.facts[0].status == "superseded"


def test_a_location_gets_its_exception_next_to_the_company_rule(ask):  # Q2, T-SCOPE-01, T-SCOPE-02
    hamburg = ask("What is the order cut-off?", location=HAMBURG)
    assert "15:00" in hamburg.answer and "12:00" in hamburg.answer
    berlin = ask("What is the order cut-off?", location=BERLIN)
    assert "15:00" in berlin.answer and "12:00" not in berlin.answer


def test_a_question_the_material_does_not_answer_is_not_known(ask):  # Q7, T-ANS-01
    assert ask("What is the fuel budget in Frankfurt?", role=CHIEF).answer == NOT_KNOWN
