"""The six real sources through POST /ingest with the real model, then every test question through POST /query
(T-NEW-01 baseline, T-ING-*, T-TIME-*). Slow (several minutes, a few euros the first time; the language-model
answers are cached on disk afterwards). The sources are not published: without data/ the module is skipped."""

import pytest

from tests.e2e import real_world as rw

pytestmark = [pytest.mark.e2e, pytest.mark.slow]

import questions  # noqa: E402

REPORT_KEYS = {"added", "confirmed", "superseded", "disputed", "pending", "ended", "affected"}


def test_every_source_has_a_full_report(company):
    _, reports = company
    assert list(reports) == ["DOC-01", "DOC-02", "INT-01", "INT-02", "INT-03", "INT-04"]
    for r in reports.values():
        assert REPORT_KEYS <= set(r) and r["warnings"] == []


def test_the_baseline_document_is_added_as_it_is_not_disputed(company):  # T-ING-01
    doc01 = company[1]["DOC-01"]
    assert len(doc01["added"]) > 300
    assert len(doc01["disputed"]) <= len(doc01["added"]) // 20
    assert doc01["superseded"] == [] and doc01["pending"] == []


def test_interview_two_changes_the_freeze_and_what_it_affects(company):  # T-ING-04, T-TIME-01
    int02 = company[1]["INT-02"]
    assert any(c["valid_from"] == "2026-05-04" for c in int02["superseded"]), int02["superseded"]
    assert int02["affected"], "a changed freeze time must list what depends on it"


def test_a_proposal_without_approval_stays_pending(company):  # T-ING-07
    int03 = company[1]["INT-03"]
    assert any("CR-2026-031" in p["statement"] or "request" in p["statement"].lower() for p in int03["pending"]), int03["pending"]
    assert all(p["needs_approval_from"] for p in int03["pending"])


def test_conflicting_statements_by_a_driver_are_disputed_not_applied(company):  # T-ING-06
    int04 = company[1]["INT-04"]
    assert int04["disputed"], "a driver cannot change the call order or the decision time"
    assert int04["superseded"] == []


def test_loading_a_source_twice_changes_nothing(company, driver):  # T-ING-03
    client, _ = company
    before = {"nodes": rw.graph_size(driver)}
    path = next(p for sid, p in rw.sources_in(rw.DATA) if sid == "INT-01")
    again = rw.ingest_file(client, path)
    assert again["outcome"] == "unchanged" and again["added"] == [] and again["superseded"] == []
    assert rw.graph_size(driver) == before["nodes"]


QUESTIONS = questions.load()


@pytest.mark.parametrize("question", QUESTIONS, ids=[q["id"] for q in QUESTIONS])
def test_test_question(company, question):  # T-NEW-01
    client, _ = company
    body = {"question": question["question"], "reader": question["reader"]}
    if question.get("as_of"):
        body["as_of"] = question["as_of"]
    r = client.post("/query", json=body)
    assert r.status_code == 200, r.text
    assert questions.check(question, r.json()) == []
