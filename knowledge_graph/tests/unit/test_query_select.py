"""Time, scope and sort of a query on given facts: pure code, no graph, no LLM."""

from datetime import date

from kg.graph.models import Fact
from kg.permissions import SourceRef, VisibleFact
from kg.query.notes import open_point_note, validity
from kg.query.select import Scope, select

HH, BE = "ent:location:hamburg", "ent:location:berlin"
PORT, P1 = "ent:condition:port-orders", "ent:condition:p1-orders"
D = date


def vf(fid, value="x", attribute="cut-off", scope_key="company-wide", status="valid", kind="rule",
       valid_from=D(2026, 2, 1), valid_to=None, subject="ent:step:cutoff", **kw) -> VisibleFact:
    fact = Fact(id=fid, kind=kind, statement=f"{attribute} {value}", attribute=attribute, value=value, subject_id=subject,
                scope_key=scope_key, status=status, valid_from=valid_from, valid_to=valid_to,
                recorded_on=D(2026, 12, 14), **kw)
    return VisibleFact(fact, [SourceRef("S", "t", "k", None, "p", None, None, None)])


def answers(facts, day=D(2026, 6, 1), where=(), named=(), **kw):
    sel = select(facts, day, Scope(frozenset(where), frozenset(named)), **kw)
    return [v.fact.id for v in sel.answer], [v.fact.id for v in sel.later], [v.fact.id for v in sel.open_points]


CUTOFF = [vf("general", "15:00"), vf("hh-port", "12:00", scope_key=f"{HH}|{PORT}")]


def test_a_reader_at_the_location_gets_the_rule_and_the_exception():  # T-SCOPE-01
    assert answers(CUTOFF, where=[HH])[0] == ["general", "hh-port"]


def test_a_reader_elsewhere_gets_only_the_company_rule():  # T-SCOPE-02
    assert answers(CUTOFF, where=[BE])[0] == ["general"]
    assert answers(CUTOFF)[0] == ["general"]  # reader's location unknown: company-wide only


def test_naming_the_condition_gives_the_exception_alone():  # T-SCOPE-03
    assert answers(CUTOFF, where=[HH], named=[PORT])[0] == ["hh-port"]
    assert answers(CUTOFF, where=[BE], named=[PORT])[0] == ["general"]  # the exception is not for Berlin


def test_a_location_exception_without_a_condition_overrides_the_company_rule():  # Q2
    facts = [vf("general", "14"), vf("be", "18", scope_key=BE)]
    assert answers(facts, where=[BE])[0] == ["be"] and answers(facts, where=[HH])[0] == ["general"]


def test_a_company_wide_conditional_rule_is_shown_next_to_the_general_one():  # T-SCOPE-06
    facts = [vf("any", "30 min", attribute="delay"), vf("p1", "15 min", attribute="delay", scope_key=P1)]
    assert answers(facts)[0] == ["any", "p1"]
    assert answers(facts, named=[P1])[0] == ["p1"]


def test_a_condition_the_question_does_not_name_never_hides_the_general_rule():
    assert answers(CUTOFF, where=[HH], named=["ent:condition:retail"])[0] == ["general", "hh-port"]


def test_a_value_is_answered_on_its_day_and_the_old_one_stays_history():  # T-TIME-01, T-TIME-03
    old = vf("old", "17:30", status="superseded", valid_from=D(2026, 2, 1), valid_to=D(2026, 5, 3))
    new = vf("new", "17:00", valid_from=D(2026, 5, 4))
    assert answers([old, new], D(2026, 4, 1)) == (["old"], ["new"], [])
    assert answers([old, new], D(2026, 6, 1)) == (["new"], [], [])
    assert answers([old, new], D(2026, 5, 3))[0] == ["old"]  # the last day of the old value


def test_history_keeps_every_value_in_order_and_ignores_the_day():  # T-TIME-04
    old = vf("old", "17:30", status="superseded", valid_to=D(2026, 5, 3))
    new = vf("new", "17:00", valid_from=D(2026, 5, 4))
    assert answers([new, old], D(2020, 1, 1), history=True) == (["old", "new"], [], [])


def test_before_the_first_value_nothing_holds_but_the_start_is_known():  # T-TIME-08
    only = vf("only", "17:30", valid_from=D(2026, 2, 1))
    assert answers([only], D(2025, 12, 1)) == ([], ["only"], [])


def test_only_the_next_change_is_named_not_every_later_version():  # T-TIME-02
    v1 = vf("v1", "1", status="superseded", valid_from=D(2026, 2, 1), valid_to=D(2026, 3, 31))
    v2 = vf("v2", "2", status="superseded", valid_from=D(2026, 4, 1), valid_to=D(2026, 5, 3))
    v3 = vf("v3", "3", valid_from=D(2026, 5, 4))
    assert answers([v3, v2, v1], D(2026, 3, 1)) == (["v1"], ["v2"], [])
    assert answers([v3, v2, v1], D(2026, 1, 1)) == ([], ["v1"], [])  # the earliest start, whatever the status now


def test_a_start_known_only_to_the_month_holds_inside_that_month():  # T-TIME-11
    f = vf("debrief", valid_from=D(2026, 4, 1), valid_from_precision="month", valid_from_phrase="since April")
    assert answers([f], D(2026, 4, 10))[0] == ["debrief"] and answers([f], D(2026, 3, 31))[1] == ["debrief"]
    assert validity(f.fact) == "since April 2026 (the exact day is not known)"


def test_an_unknown_start_holds_from_when_it_was_first_known():  # T-TIME-14
    f = vf("flag", kind="practice", valid_from=None, known_since=D(2026, 5, 6))
    assert answers([f], D(2025, 6, 1)) == ([], [], [])  # practice: never in the answer, not yet known
    assert answers([f], D(2026, 6, 1)) == ([], [], ["flag"]) and "known to hold since 2026-05-06" in validity(f.fact)


def test_disputed_pending_and_practice_are_open_points_and_never_the_answer():  # T-ANS-05, T-KIND-04
    facts = [vf("rule", "17:00"), vf("disp", "17:30", status="disputed"), vf("prop", "16:30", status="proposed"),
             vf("prac", "slips", attribute="slip", kind="practice")]
    assert answers(facts) == (["rule"], [], ["disp", "prop", "prac"])
    assert answers(facts[1:])[0] == []  # nothing else turns into an answer


def test_a_practice_that_ends_is_still_held_until_its_last_day():  # T-ING-28
    ended = vf("debrief", kind="practice", attribute="debrief", status="ended", valid_to=D(2026, 7, 16))
    assert answers([ended], D(2026, 7, 10)) == ([], [], ["debrief"])
    assert answers([ended], D(2026, 7, 20)) == ([], [], [])


def test_a_practice_that_only_describes_work_is_not_a_rule_even_when_it_is_all_there_is():  # T-KIND-05
    assert answers([vf("prac", kind="practice", attribute="customs hold")]) == ([], [], ["prac"])


def test_the_scope_filter_applies_to_open_points_too():
    facts = [vf("hh", status="disputed", scope_key=HH), vf("cw", status="proposed")]
    assert answers(facts, where=[BE])[2] == ["cw"]


def test_whole_process_answers_follow_the_given_step_order():  # T-ANS-03
    a, b = vf("a", subject="ent:step:a", attribute="x"), vf("b", subject="ent:step:b", attribute="x")
    assert answers([a, b], order={"ent:step:b": 0, "ent:step:a": 1})[0] == ["b", "a"]


def test_open_points_are_worded_by_kind_and_status():
    disputed = vf("d", status="disputed", stated_by_person="Dora", stated_by_role="Driver").fact
    pending = vf("p", status="proposed", approval_required_from="Chief", approval_ref="CR-1").fact
    practice = vf("x", kind="practice").fact
    assert open_point_note(disputed) == "Disputed claim (stated by Dora, Driver): not the rule; the valid rule stays in force."
    assert open_point_note(pending) == "Pending (CR-1): not in force until approved by Chief."
    assert open_point_note(practice) == "Practice: how work is done, not the rule."
    assert open_point_note(vf("q", status="disputed").fact).startswith("Disputed claim:")  # speaker hidden or unknown


def test_a_change_decided_after_the_day_is_no_upcoming_news_for_that_day():  # T-TIME-17
    old = vf("old", "17:30", valid_to=D(2026, 5, 3))
    new = vf("new", "17:00", valid_from=D(2026, 5, 4))
    new = VisibleFact(new.fact, [SourceRef("INT-02", "t", "k", D(2026, 4, 21), "p", None, None, None)])
    assert answers([old, new], day=D(2026, 4, 1))[:2] == (["old"], [])  # decided on 21 April: not known on 1 April
    assert answers([old, new], day=D(2026, 4, 25))[:2] == (["old"], ["new"])  # decided: announced as upcoming
    assert answers([new], day=D(2026, 4, 1))[:2] == ([], ["new"])  # nothing holds yet: says when knowledge starts
