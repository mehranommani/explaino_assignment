"""The whole write path against Neo4j with the extraction scripted (no LLM); see scripted.py."""

from datetime import date

import pytest

from kg.graph.models import Entity, Fact
from kg.graph.repository import _props
from kg.graph.vocabulary import FactStatus
from kg.ingest import pipeline as pipeline_module
from tests.helpers import gated
from tests.integration.scripted import (
    CHIEF,
    HEAD,
    LIST_TIMING,
    REF,
    REF_ID,
    TODAY,
    P,
    freeze,
    start,
)

pytestmark = pytest.mark.integration


def all_facts(repo):
    return [Fact(**_props(r["n"])) for r in repo._run("MATCH (f:Fact) RETURN f AS n")]


def test_the_first_sources_are_added_with_links_and_all_buckets(run, repo):
    report = start(run)
    assert {repo.get_fact(a.fact_id).value for a in report.added} == {"17:30", "at the freeze"}
    assert report.model_dump().keys() >= {"added", "confirmed", "superseded", "disputed", "pending", "ended", "affected", "dropped"}
    fact = repo.get_fact(report.added[0].fact_id)
    assert fact.status == FactStatus.VALID and fact.valid_from == date(2026, 3, 1) and fact.recorded_on == TODAY
    edges = {(e["type"], e["id"]) for e in repo.read("Fact", fact.id)["out"]}
    assert ("STATED_IN", "ZZ-TEST-DOC") in edges and ("ABOUT", fact.subject_id) in edges


def test_the_same_source_twice_changes_nothing(run, repo):
    start(run)
    def counts():
        return (repo._run("MATCH (n) RETURN count(n) AS c")[0]["c"], repo._run("MATCH ()-[r]->() RETURN count(r) AS c")[0]["c"])

    before = counts()
    again = start(run)
    assert again.outcome == "unchanged" and not again.added and not again.confirmed and not again.superseded
    assert counts() == before


def test_an_authorised_change_supersedes_and_reports_what_it_touches(run, repo):
    start(run)
    report = run("ZZ-TEST-HEAD", [freeze("17:00", proposed_valid_from="2026-05-04", decision_refs=[REF], change_type="changes")],
                 date="2026-04-21", **HEAD)
    old, new = (repo.get_fact(report.superseded[0].old_fact_id), repo.get_fact(report.superseded[0].new_fact_id))
    assert (old.value, old.status, old.valid_to) == ("17:30", FactStatus.SUPERSEDED, date(2026, 5, 3))
    assert (new.value, new.status, new.valid_from) == ("17:00", FactStatus.VALID, date(2026, 5, 4))
    assert report.superseded[0].valid_from == "2026-05-04"
    replaces = [e for e in repo.read("Fact", new.id)["out"] if e["type"] == "REPLACES"]
    assert [e["id"] for e in replaces] == [old.id] and str(replaces[0]["rel"]["valid_from"]) == "2026-05-04"
    assert REF_ID in {e["id"] for e in repo.read("Fact", new.id)["out"] if e["type"] == "BASED_ON"}
    names = {a.name: a for a in report.affected}
    assert any("loading list" in n.lower() for n in names)  # depends on the freeze fact
    assert P + "Check" in names and "before" in names[P + "Check"].because_of  # the step before the freeze
    assert CHIEF in names and "responsible" in names[CHIEF].because_of
    assert all(a.because_of for a in report.affected)


def test_a_removal_ends_the_fact_and_keeps_it(run, repo):
    start(run)
    report = run("ZZ-TEST-END", [freeze("17:30", proposed_valid_from="2026-06-01", change_type="ends",
                                          decision_refs=[REF])], date="2026-05-20", **HEAD)
    assert [e.valid_to for e in report.ended] == ["2026-05-31"]
    ended = repo.get_fact(report.ended[0].fact_id)
    assert ended.status == FactStatus.ENDED and ended.valid_to == date(2026, 5, 31)
    assert any("loading list" in a.name.lower() for a in report.affected)


def test_sources_keep_their_audience_and_a_confirming_source_widens_the_fact(run, repo):
    start(run)
    repo.upsert_entity(Entity(id="ent:role:zz-test-crew", kind="role", name=P + "Crew"))
    run("ZZ-TEST-OFFICE", [freeze("17:30")], date="2026-03-05", visible_to=[P + "Office"], **HEAD)
    report = run("ZZ-TEST-CREW", [freeze("17:30")], date="2026-03-06", visible_to=[P + "Crew", P + "Nobody"], **HEAD)
    fact = repo.get_fact(report.confirmed[0].fact_id)
    assert set(fact.visible_to) == {P + "Office", P + "Crew", P + "Nobody"}  # the names as given; access uses links
    assert [t["id"] for t in repo.traverse("Source", "ZZ-TEST-CREW", "VISIBLE_TO")] == ["ent:role:zz-test-crew"]
    entries = {e.name: e for e in report.audience.entries}
    assert entries[P + "Crew"].entity == P + "Crew" and entries[P + "Nobody"].matched_by == "unresolved"
    assert report.audience.readable_by == [P + "Crew"] and repo.find_entities_by_key("zz-test-nobody") == []
    assert any(P + "Nobody" in w for w in report.warnings)


def test_a_role_introduced_later_gets_access_to_an_earlier_source(run, repo):
    start(run)
    first = run("ZZ-TEST-EARLY", [freeze("17:30")], date="2026-03-05", visible_to=[P + "Late Role"], **HEAD)
    assert first.audience.readable_by == []
    repo.upsert_entity(Entity(id="ent:role:zz-test-late-role", kind="role", name=P + "Late Role"))
    later = run("ZZ-TEST-LATE", [freeze("17:30")], date="2026-03-06", **HEAD)
    assert [t["id"] for t in repo.traverse("Source", "ZZ-TEST-EARLY", "VISIBLE_TO")] == ["ent:role:zz-test-late-role"]
    assert f"Access: ZZ-TEST-EARLY (uploaded earlier) is now visible to {P}Late Role" in later.summary


def _approved(date_, approved_by, **kw):
    return dict(kind="process_document", status="approved", date=date_, effective_from=date_, author=P + "Pia",
                role=P + "Planner", approved_by=approved_by, location="company-wide", **kw)


def test_a_new_version_of_a_document_replaces_what_the_old_one_said(run, repo):
    start(run)
    report = run("ZZ-TEST-DOC", [freeze("17:15"), LIST_TIMING], **_approved("2026-06-01", f"{P}Hanna ({CHIEF})", version="2"))
    assert [(repo.get_fact(x.old_fact_id).value, repo.get_fact(x.new_fact_id).value) for x in report.superseded] == [("17:30", "17:15")]


def test_an_approver_written_without_a_role_counts_with_the_role_they_hold(run, repo):
    start(run)  # says Hanna holds the role of the Chief
    report = run("ZZ-TEST-V2", [freeze("17:00")], **_approved("2026-04-01", P + "Hanna"))
    assert [repo.get_fact(x.new_fact_id).value for x in report.superseded] == ["17:00"] and not report.disputed


def test_an_older_source_is_accepted_with_a_warning(run):
    start(run)
    report = run("ZZ-TEST-OLD", [freeze("17:30")], date="2026-01-10", **HEAD)
    assert any("date order" in w for w in report.warnings) and report.confirmed


def test_a_failure_in_the_middle_of_a_source_leaves_nothing_of_it(run, repo, monkeypatch):
    start(run)
    before = sorted(f.id for f in all_facts(repo))
    real, calls = pipeline_module.decide, []

    def failing(*args, **kw):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("boom")
        return real(*args, **kw)

    monkeypatch.setattr(pipeline_module, "decide", failing)
    with pytest.raises(RuntimeError):
        run("ZZ-TEST-FAIL", [freeze("17:00", proposed_valid_from="2026-05-04", change_type="changes"), LIST_TIMING],
            date="2026-04-21", **HEAD)
    assert repo.get_source("ZZ-TEST-FAIL") is None
    assert sorted(f.id for f in all_facts(repo)) == before
    assert all(f.status == FactStatus.VALID for f in all_facts(repo))


def test_an_unusable_governance_statement_is_dropped_not_decided(run, repo):
    odd = gated(subject_name="company-wide rule", subject_kind="rule_class", rule_class="governance policy",
                attribute="may be changed by", value="whoever is on duty (usually)", statement="changed by the duty")
    report = run("ZZ-TEST-ODD", [odd], date="2026-02-02", **HEAD)
    assert [d.type for d in report.dropped] == ["governance"] and not report.added and not report.disputed


def test_who_decides_one_specific_thing_is_kept_as_a_rule_about_that_thing(run, repo):
    """Problem 1: "only the Chief puts a customer into P1" is labelled governance but is about one thing, not a kind
    of rule. It used to be dropped; it is a rule about that thing."""
    p1 = gated(subject_name=P + "P1 assignment", subject_kind="thing", rule_class="governance policy",
               attribute="decided by", value=CHIEF, statement="Only the Chief puts a customer into P1")
    report = run("ZZ-TEST-P1", [p1], kind="process_document", status="approved", date="2026-02-02", **HEAD)
    assert not report.dropped and len(report.added) == 1
    fact = repo.get_fact(report.added[0].fact_id)
    assert (fact.kind, fact.value, fact.status) == ("rule", CHIEF, "valid")


def test_an_old_value_restated_without_authority_is_disputed_and_the_history_stays(run, repo):
    start(run)
    changed = run("ZZ-TEST-HEAD", [freeze("17:00", proposed_valid_from="2026-05-04", decision_refs=[REF], change_type="changes")],
                  date="2026-04-21", **HEAD)
    old_id = changed.superseded[0].old_fact_id
    report = run("ZZ-TEST-DRV", [freeze("17:30", speaker_role=P + "Driver")], date="2026-05-19",
                 author=P + "Dora", role=P + "Driver", location=P + "Berlin")
    assert [d.fact_id for d in report.disputed] and report.disputed[0].fact_id != old_id
    assert report.disputed[0].conflicts_with == changed.superseded[0].new_fact_id
    old = repo.get_fact(old_id)
    assert (old.status, old.valid_to) == (FactStatus.SUPERSEDED, date(2026, 5, 3))
    assert repo.get_fact(report.disputed[0].fact_id).status == FactStatus.DISPUTED


def test_a_source_without_an_audience_is_warned_about(run):
    report = run("ZZ-TEST-NOAUD", [freeze("17:30")], date="2026-03-02", **HEAD)
    assert any("visible_to" in w for w in report.warnings)
    quiet = run("ZZ-TEST-AUD", [freeze("17:30")], date="2026-03-03", visible_to=["all employees"], **HEAD)
    assert not any("visible_to" in w for w in quiet.warnings)
