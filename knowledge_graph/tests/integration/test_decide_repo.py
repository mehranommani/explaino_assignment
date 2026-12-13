from datetime import date

import pytest

from kg.graph.models import Fact, Source
from kg.ingest import resolve as resolve_module
from kg.ingest.extract import ExtractionResult
from kg.ingest.resolve import Resolver
from kg.ingest.resolve_source import resolve_extraction
from kg.llm.fake import FakeProvider
from tests.helpers import gated

pytestmark = pytest.mark.integration
ALL = "ent:group:all-employees"


@pytest.fixture
def cleanup(driver, monkeypatch):
    monkeypatch.setattr(resolve_module, "judge_entities", lambda llm, cases: [None] * len(cases))
    with driver.session() as s:
        existed = s.run("MATCH (n {id: $id}) RETURN count(n) AS c", id=ALL).single()["c"] > 0
    yield
    with driver.session() as s:
        s.run("MATCH (n) WHERE n.id CONTAINS 'zz-test' OR n.id CONTAINS 'zztest' DETACH DELETE n").consume()
        if not existed:
            s.run("MATCH (n {id: $id}) DETACH DELETE n", id=ALL).consume()


def fact(fid, status="valid", **kw):
    base = dict(id=fid, kind="rule", statement="s", attribute="freeze time", value="17:30", value_type="time",
                status=status, recorded_on=date(2026, 12, 14), subject_id="ent:step:zz-test-freeze",
                scope_key="company-wide")
    return Fact(**{**base, **kw})


def test_facts_keep_subject_scope_key_and_approval_ref_and_can_be_found(repo, track):  # T-DEC-01
    a = fact("fact:zz-test-a")
    b = fact("fact:zz-test-b", status="proposed", approval_ref="CR-ZZTEST-1", approval_state="pending",
             scope_key="ent:location:zz-test-hh")
    other = fact("fact:zz-test-c", subject_id="ent:step:zz-test-other")
    for f in (a, b, other):
        repo.upsert_fact(f)
        track(f.id)
    assert [f.id for f in repo.facts_about_subject("ent:step:zz-test-freeze")] == ["fact:zz-test-a", "fact:zz-test-b"]
    got = repo.proposed_by_ref(["CR-ZZTEST-1"])
    assert [f.id for f in got] == ["fact:zz-test-b"] and got[0].scope_key == "ent:location:zz-test-hh"
    assert repo.proposed_by_ref(["CR-ZZTEST-2"]) == []


def test_the_approver_of_an_approved_document_carries_the_authority(repo, cleanup):  # T-DEC-02
    src = Source(id="ZZ-TEST-DOC", kind="process_document", status="approved", author="ZZ Test Pia",
                 role="ZZ Test Process Manager", location="company-wide", date=date(2026, 1, 15),
                 approved_by="ZZ Test Hanna (ZZ Test Head)", effective_from=date(2026, 2, 1))
    out = resolve_extraction(Resolver(repo, FakeProvider(), today=lambda: date(2026, 12, 14)), src,
                             ExtractionResult(claims=[gated(subject_name="ZZ Test Freeze", subject_kind="step")]))
    rc = out.claims[0]
    assert rc.speaker_role_id == "ent:role:zz-test-process-manager"
    assert rc.authority_role_id == "ent:role:zz-test-head" and rc.speaker_location_id is None


def test_an_interview_speaker_carries_their_own_authority_and_site(repo, cleanup):  # T-DEC-03
    src = Source(id="ZZ-TEST-INT", kind="interview_transcript", author="ZZ Test Max", role="ZZ Test Keeper",
                 location="ZZ Test Hamburg", date=date(2026, 5, 6))
    out = resolve_extraction(Resolver(repo, FakeProvider(), today=lambda: date(2026, 12, 14)), src,
                             ExtractionResult(claims=[gated(subject_name="ZZ Test Lanes", subject_kind="step")]))
    rc = out.claims[0]
    assert rc.authority_role_id == rc.speaker_role_id == "ent:role:zz-test-keeper"
    assert rc.speaker_location_id == "ent:location:zz-test-hamburg"
