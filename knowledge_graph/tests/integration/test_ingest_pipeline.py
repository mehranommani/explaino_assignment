"""The whole write path against Neo4j with the extraction scripted (no LLM). Roles and steps are made up.
Needs a graph without real governance for "company-wide rule", so it skips when there is one."""

from datetime import date

import pytest

from kg.graph.models import Fact
from kg.graph.repository import _props
from kg.graph.vocabulary import FactStatus
from kg.ingest import pipeline as pipeline_module
from kg.ingest import resolve as resolve_module
from kg.ingest.parse import from_json
from kg.ingest.pipeline import Ingestor
from kg.ingest.schemas import ExtractionResult, Relation
from kg.llm.fake import FakeProvider
from tests.helpers import gated

pytestmark = pytest.mark.integration
TODAY = date(2026, 12, 14)
CLASS_ID = "ent:rule_class:company-wide-rule"
ALL = "ent:group:all-employees"
REF = "LOG-9999-901"
REF_ID = "ent:decision_note:log-9999-901"
P = "ZZ Test "
CHIEF = P + "Chief"


@pytest.fixture
def run(repo, driver, monkeypatch):
    """ingest(source id, claims, relations=...) -> report, with the extraction scripted."""
    existed = {i: repo._run("MATCH (n {id: $id}) RETURN count(n) AS c", id=i)[0]["c"] > 0 for i in (CLASS_ID, ALL)}
    if existed[CLASS_ID] and repo._run("MATCH (:Fact)-[:ABOUT]->(:Entity {id: $id}) RETURN 1 LIMIT 1", id=CLASS_ID):
        pytest.skip("the graph holds real governance; this test needs a clean one")
    monkeypatch.setattr(resolve_module, "judge_entities", lambda llm, cases: [None] * len(cases))
    monkeypatch.setattr(resolve_module, "judge_attributes", lambda llm, cases: [None] * len(cases))
    plan: dict[str, ExtractionResult] = {}
    ingestor = Ingestor(repo, FakeProvider(), today=lambda: TODAY, extract=lambda parsed: plan[parsed.source.id])

    def ingest(sid, claims, relations=(), kind="interview_transcript", **meta):
        plan[sid] = ExtractionResult(claims=list(claims), relations=list(relations))
        return ingestor.ingest(from_json({"id": sid, "kind": kind, "content": f"text of {sid}", **meta}))

    yield ingest
    with driver.session() as s:
        s.run("MATCH (f:Fact)-[:STATED_IN]->(x:Source) WHERE x.id STARTS WITH 'ZZ-TEST' DETACH DELETE f").consume()
        s.run("MATCH (n) WHERE toLower(n.id) CONTAINS 'zz-test' OR n.id = $ref DETACH DELETE n", ref=REF_ID).consume()
        for entity_id, was_there in existed.items():
            if not was_there:
                s.run("MATCH (n {id: $id}) DETACH DELETE n", id=entity_id).consume()


GOVERNANCE = gated(subject_name="company-wide rule", subject_kind="rule_class", rule_class="governance policy",
                   attribute="may be changed by", value=CHIEF, principle="A1",
                   statement="Only the Chief changes company-wide rules", passage="Only the Chief changes")


def freeze(value, **kw):
    return gated(subject_name=P + "Tour freeze", subject_kind="step", attribute="freeze time", value=value,
                 statement=f"The tour plan is frozen at {value}", **kw)


LIST_TIMING = gated(subject_name=P + "Loading list", subject_kind="step", attribute="release time", value="at the freeze",
                    value_type="text", statement="The loading list goes out at the freeze",
                    depends_on=[P + "Tour freeze: freeze time"])


def part_of(step, order):
    return Relation(from_name=P + step, from_kind="step", relation="PART_OF", to_name=P + "Route planning",
                    to_kind="process", order=order, passage="p", chunk=0)


OWNED = Relation(from_name=P + "Tour freeze", from_kind="step", relation="OWNED_BY", to_name=CHIEF, to_kind="role",
                 order=None, passage="p", chunk=0)
HEAD = dict(author=P + "Hanna", role=CHIEF, location=P + "Munich")


def start(run):
    run("ZZ-TEST-GOV", [GOVERNANCE], kind="process_document", status="approved", date="2026-02-02",
        author=P + "Pia", role=P + "Planner", approved_by=f"{P}Hanna ({CHIEF})", location="company-wide")
    return run("ZZ-TEST-DOC", [freeze("17:30"), LIST_TIMING],
               [part_of("Check", 2), part_of("Tour freeze", 3), OWNED], kind="process_document", status="approved",
               date="2026-03-01", effective_from="2026-03-01", author=P + "Pia", role=P + "Planner",
               approved_by=f"{P}Hanna ({CHIEF})", location="company-wide")


def all_facts(repo):
    return [Fact(**_props(r["n"])) for r in repo._run("MATCH (f:Fact) RETURN f AS n")]


def test_the_first_sources_are_added_with_links_and_all_buckets(run, repo):  # T-ING-20, T-ING-10
    report = start(run)
    assert {repo.get_fact(a.fact_id).value for a in report.added} == {"17:30", "at the freeze"}
    assert report.model_dump().keys() >= {"added", "confirmed", "superseded", "disputed", "pending", "ended", "affected", "dropped"}
    fact = repo.get_fact(report.added[0].fact_id)
    assert fact.status == FactStatus.VALID and fact.valid_from == date(2026, 3, 1) and fact.recorded_on == TODAY
    edges = {(e["type"], e["id"]) for e in repo.read("Fact", fact.id)["out"]}
    assert ("STATED_IN", "ZZ-TEST-DOC") in edges and ("ABOUT", fact.subject_id) in edges


def test_the_same_source_twice_changes_nothing(run, repo):  # T-ING-18
    start(run)
    def counts():
        return (repo._run("MATCH (n) RETURN count(n) AS c")[0]["c"], repo._run("MATCH ()-[r]->() RETURN count(r) AS c")[0]["c"])

    before = counts()
    again = start(run)
    assert again.outcome == "unchanged" and not again.added and not again.confirmed and not again.superseded
    assert counts() == before


def test_an_authorised_change_supersedes_and_reports_what_it_touches(run, repo):  # T-ING-05, T-ING-16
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


def test_a_removal_ends_the_fact_and_keeps_it(run, repo):  # T-ING-15
    start(run)
    report = run("ZZ-TEST-END", [freeze("17:30", proposed_valid_from="2026-06-01", change_type="ends",
                                          decision_refs=[REF])], date="2026-05-20", **HEAD)
    assert [e.valid_to for e in report.ended] == ["2026-05-31"]
    ended = repo.get_fact(report.ended[0].fact_id)
    assert ended.status == FactStatus.ENDED and ended.valid_to == date(2026, 5, 31)
    assert any("loading list" in a.name.lower() for a in report.affected)


def test_sources_keep_their_audience_and_a_confirming_source_widens_the_fact(run, repo):  # T-ING-17
    start(run)
    run("ZZ-TEST-OFFICE", [freeze("17:30")], date="2026-03-05", visible_to=[P + "Office"], **HEAD)
    report = run("ZZ-TEST-CREW", [freeze("17:30")], date="2026-03-06", visible_to=[P + "Crew"], **HEAD)
    fact = repo.get_fact(report.confirmed[0].fact_id)
    assert set(fact.visible_to) == {P + "Office", P + "Crew"}
    assert [t["id"] for t in repo.traverse("Source", "ZZ-TEST-CREW", "VISIBLE_TO")] == ["ent:role:zz-test-crew"]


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
                attribute="may be changed by", value="explicit statement", statement="changed by explicit statement")
    report = run("ZZ-TEST-ODD", [odd], date="2026-02-02", **HEAD)
    assert [d.type for d in report.dropped] == ["governance"] and not report.added and not report.disputed


def test_an_old_value_restated_without_authority_is_disputed_and_the_history_stays(run, repo):  # T-ING-08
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
