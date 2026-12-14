"""POST /ingest over HTTP with the extraction scripted (no LLM): input formats, errors, the report."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from kg.api import create_app
from kg.graph.repository import GraphRepository
from kg.ingest import pipeline as pipeline_module
from kg.ingest import resolve as resolve_module
from kg.ingest.pipeline import Ingestor
from kg.ingest.schemas import ExtractionResult
from kg.llm.fake import FakeProvider
from tests.helpers import gated

pytestmark = pytest.mark.integration
BUCKETS = {"added", "confirmed", "superseded", "disputed", "pending", "ended", "affected", "dropped"}
NOTE = gated(subject_name="ZZ Test Dock gate", subject_kind="step", attribute="opening time", value="06:00",
             value_type="time", statement="The dock gate opens at 06:00", rule_class="location exception")


@pytest.fixture
def client(driver, monkeypatch):
    monkeypatch.setattr(resolve_module, "judge_entities", lambda llm, cases: [None] * len(cases))
    monkeypatch.setattr(resolve_module, "judge_attributes", lambda llm, cases: [None] * len(cases))
    monkeypatch.setattr(pipeline_module, "mark_overlap", lambda llm, claims, facts_about: None)  # every other value conflicts

    def make(d):
        return Ingestor(GraphRepository(d), FakeProvider(), today=lambda: date(2026, 12, 14),
                        extract=lambda parsed: ExtractionResult(claims=[NOTE]))

    with TestClient(create_app(make)) as c:
        yield c
    with driver.session() as s:
        s.run("MATCH (f:Fact)-[:STATED_IN]->(x:Source) WHERE x.id STARTS WITH 'ZZ-TEST' DETACH DELETE f").consume()
        s.run("MATCH (n) WHERE toLower(n.id) CONTAINS 'zz-test' DETACH DELETE n").consume()
        s.run("MATCH (n:Entity {id: 'ent:group:all-employees'}) WHERE NOT (n)--() DETACH DELETE n").consume()


def body(sid, **kw):
    return {"source_id": sid, "type": "interview_transcript", "title": "t", "date": "2026-06-01", "author": "ZZ Test Max",
            "role": "ZZ Test Keeper", "location": "ZZ Test Hamburg", "visible_to": ["ZZ Test Keeper"],
            "content": "Max: The dock gate opens at 06:00.", **kw}


def test_json_in_the_assignments_format_returns_all_buckets(client):  # T-ING-20
    r = client.post("/ingest", json=body("ZZ-TEST-API1"))
    assert r.status_code == 200
    data = r.json()
    assert BUCKETS <= set(data) and data["source_id"] == "ZZ-TEST-API1" and len(data["added"]) == 1


def test_the_same_source_twice_is_reported_as_unchanged(client):  # T-ING-18
    client.post("/ingest", json=body("ZZ-TEST-API2"))
    again = client.post("/ingest", json=body("ZZ-TEST-API2")).json()
    assert again["outcome"] == "unchanged" and again["added"] == [] and BUCKETS <= set(again)


def test_markdown_with_front_matter_and_a_multipart_upload_work_too(client):
    md = "---\nid: ZZ-TEST-API3\nkind: interview_transcript\ndate: 2026-06-02\nauthor: ZZ Test Max\n---\nMax: The gate opens at 06:00.\n"
    raw = client.post("/ingest", content=md, headers={"content-type": "text/markdown"})
    assert raw.status_code == 200 and raw.json()["source_id"] == "ZZ-TEST-API3"
    up = client.post("/ingest", files={"file": ("note.md", md.replace("API3", "API4"), "text/markdown")})
    assert up.status_code == 200 and up.json()["source_id"] == "ZZ-TEST-API4"
    meta = client.post("/ingest", files={"file": ("note.md", "---\ntitle: x\n---\nhello there")},
                       data={"id": "ZZ-TEST-API5", "kind": "email"})
    assert meta.status_code == 200 and meta.json()["source_id"] == "ZZ-TEST-API5"


def test_bad_input_gets_a_clear_error(client):
    assert client.post("/ingest", json={"type": "email", "content": "x"}).status_code == 422
    assert client.post("/ingest", json=body("ZZ-TEST-API6", content="")).status_code == 422
    assert client.post("/ingest", json=[1, 2]).status_code == 422
    assert client.post("/ingest", content="x", headers={"content-type": "application/zip"}).status_code == 415
    assert client.post("/ingest", files={"other": ("a.md", "x")}).status_code == 422


def test_a_model_failure_is_a_502_with_a_message_not_a_server_error(driver):  # T-API-05
    from kg.llm.base import LLMError

    def broken(parsed):
        raise LLMError("LLM returned invalid JSON")

    def make(d):
        return Ingestor(GraphRepository(d), FakeProvider(), today=lambda: date(2026, 12, 14), extract=broken)

    with TestClient(create_app(make)) as c:
        r = c.post("/ingest", json=body("ZZ-TEST-API9"))
    assert r.status_code == 502 and "language model" in r.json()["detail"] and "invalid JSON" in r.json()["detail"]
