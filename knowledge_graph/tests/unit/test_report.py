"""The ingest report maps each decision to its bucket."""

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


def test_every_entry_names_the_thing_and_the_values_so_a_reader_sees_what_changed():
    names = {"ent:process:plan-freeze": "Plan freeze"}.get
    report = build_report("INT-X", list(decisions().values()), [], [], [], name_of=names)
    s = report.superseded[0]
    assert (s.subject, s.attribute, s.old_value, s.new_value) == ("Plan freeze", "freeze time", "17:30", "17:00")
    assert s.old_valid_to == "2026-05-03" and s.based_on == ["LOG-2026-009"] and s.old_statement and s.new_statement
    e = report.ended[0]
    assert (e.subject, e.value, e.statement) == ("Plan freeze", "17:30", "freeze 17:30")
    d = report.disputed[0]
    assert (d.value, d.conflicting_value) == ("30 min", "20 min")
    assert report.pending[0].would_replace is None or report.pending[0].would_replace == "17:30"
    assert report.confirmed[0].said and report.added[0].value == "17:30"


def test_the_summary_lists_the_real_changes_first_and_counts_every_bucket():
    report = build_report("INT-X", list(decisions().values()), [], [], [],
                          name_of={"ent:process:plan-freeze": "Plan freeze"}.get)
    assert report.summary[0] == "Changed: Plan freeze · freeze time: 17:30 -> 17:00 from 2026-05-04 (LOG-2026-009)"
    assert any(line.startswith("Ended: Plan freeze") for line in report.summary)
    assert any(line.startswith("Disputed: Plan freeze") and "20 min" in line for line in report.summary)
    assert report.counts["superseded"] == 1 and report.counts["added"] == 1


def test_an_end_that_finds_nothing_is_a_warning_not_silence():
    nothing = run(rc(value="weekly review", change_type="ends"), [], verdict=ALLOWED, source=interview())
    report = build_report("INT-X", [nothing], [], [], [])
    assert report.ended == [] and any(w.startswith("nothing found to end") for w in report.warnings)


def test_no_entry_is_only_ids():
    report = build_report("INT-X", list(decisions().values()), [], [], [],
                          name_of={"ent:process:plan-freeze": "Plan freeze"}.get)
    for bucket in ("added", "confirmed", "superseded", "disputed", "pending", "ended"):
        for entry in getattr(report, bucket):
            assert entry.subject and entry.attribute, (bucket, entry)
