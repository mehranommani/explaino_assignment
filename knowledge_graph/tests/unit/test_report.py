"""The ingest report maps each decision to its bucket (T-ING-20)."""

from kg.graph.vocabulary import Node
from kg.ingest.affected import Affected
from kg.ingest.report import build_report
from tests.unit.test_decide import (
    ALLOWED,
    HAS_APPROVER,
    REFUSED,
    document,
    fact,
    interview,
    rc,
    run,
)

BUCKETS = {"added", "confirmed", "superseded", "disputed", "pending", "ended", "affected", "dropped"}


def decisions():
    change = rc(value="17:00", change_type="changes", decision_refs=["LOG-2026-009"], proposed_valid_from="2026-05-04",
                precision="day")
    return {
        "added": run(rc(value="17:30"), [], source=document()),
        "confirmed": run(rc(value="17:30"), [fact()]),
        "superseded": run(change, [fact()]),
        "disputed": run(rc(value="30 min", speaker_role="Driver"), [fact("20 min")], verdict=REFUSED),
        "pending": run(change, [fact()], verdict=HAS_APPROVER),
        "ended": run(rc(value="17:30", change_type="ends", proposed_valid_from="2026-06-01", precision="day"), [fact()],
                     verdict=ALLOWED, source=interview()),
    }


def test_every_decision_lands_in_its_own_bucket_and_all_buckets_exist():
    made = decisions()
    report = build_report("INT-X", list(made.values()), [], [], [])
    assert set(report.model_dump()) >= BUCKETS
    assert [len(getattr(report, name)) for name in made] == [1] * 6


def test_the_entries_carry_what_the_assignment_asks_for():
    report = build_report("INT-X", list(decisions().values()), [], [], [])
    s = report.superseded[0]
    assert (s.old_fact_id, s.valid_from) == (fact().id, "2026-05-04") and s.new_fact_id != s.old_fact_id
    assert report.ended[0].valid_to == "2026-05-31"
    assert report.pending[0].needs_approval_from == "Chief"
    d = report.disputed[0]
    assert d.claim and d.reason and d.conflicts_with == fact("20 min").id
    assert report.added[0].scope == "company-wide" and report.added[0].kind == "rule"


def test_affected_facts_and_entities_are_told_apart():
    items = [Affected("fact:1", Node.FACT, "the list goes out at the freeze", "depends on the freeze"),
             Affected("ent:step:check", Node.ENTITY, "Team Lead check", "is the step before the freeze")]
    report = build_report("INT-X", [], items, [], ["late"])
    assert [(a.fact_id, a.entity_id) for a in report.affected] == [("fact:1", None), (None, "ent:step:check")]
    assert report.warnings == ["late"] and report.outcome == "ingested"
