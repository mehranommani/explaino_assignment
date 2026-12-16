"""How a claim relates to what is at its point: the same in other words, in conflict, or able to
hold beside it. The model reads wording; numbers are checked in code."""

from kg.ingest.decide import Action
from kg.ingest.overlap import candidates, mark_overlap
from kg.llm.fake import FakeProvider
from tests.unit.test_decide import fact, rc, run


def text_fact(value, **kw):
    return fact(value, value_type="text", **kw)


def text_claim(value, **kw):
    return rc(value=value, value_type="text", statement=f"The decision is made {value}", **kw)


def answer(*pairs):
    return FakeProvider({"relations": [{"n": n, "relation": r} for n, r in pairs]})


def test_candidates_are_valid_facts_at_the_scope_or_wider_with_another_value():
    wider, narrower = text_fact("at once"), text_fact("at once", key="ent:location:hh")
    old = text_fact("immediately", status="superseded")
    claim = text_claim("without delay", loc="ent:location:hh")
    assert candidates(claim, [wider, narrower, old]) == [wider, narrower]
    assert candidates(text_claim("without delay"), [wider, narrower, old]) == [wider]


def test_a_value_that_is_there_already_needs_no_judge():
    assert candidates(text_claim("at once"), [text_fact("at once"), text_fact("immediately")]) == []


def test_approving_ending_and_proposing_are_not_compared():
    for kind in ("approves", "ends", "proposes"):
        assert candidates(rc(value="x", value_type="text", change_type=kind), [text_fact("y")]) == []


def test_the_answer_is_kept_per_fact_and_only_offered_numbers_count():
    first, second, third = text_fact("at once"), text_fact("after lunch"), text_fact("never")
    claim = text_claim("without delay")
    llm = answer((1, "same"), (2, "compatible"), (3, "conflicts"), (9, "same"))
    mark_overlap(llm, [claim], lambda subject: [first, second, third])
    assert (claim.same_as, claim.compatible_with) == ({first.id}, {second.id}) and llm.calls == 1


def test_other_numbers_are_never_the_same_whatever_the_model_says():
    old = text_fact("within 20 minutes")
    claim = text_claim("within 30 minutes")
    mark_overlap(answer((1, "same")), [claim], lambda subject: [old])
    assert claim.same_as == frozenset()  # a conflict: the number decides
    same = text_claim("within 20 minutes how to go on")
    mark_overlap(answer((1, "same")), [same], lambda subject: [old])
    assert same.same_as == {old.id}


def test_how_often_a_number_is_written_does_not_make_two_statements_differ():
    """The reported case: one source writes "ten minutes" (digits only in the value), the rule writes "10" twice."""
    rule = fact("10 minutes", value_type="duration", statement="Drivers are at the gate 10 minutes before the slot")
    words = rc(value="within 10 minutes before slot", value_type="text",
               statement="Drivers must be at the gate ten minutes before the slot starts")
    mark_overlap(answer((1, "same")), [words], lambda subject: [rule])
    assert words.same_as == {rule.id}
    assert run(words, [rule]).action == Action.CONFIRMED


def test_nothing_is_asked_where_there_is_nothing_to_compare():
    claim = text_claim("without delay")
    llm = answer((1, "same"))
    mark_overlap(llm, [claim], lambda subject: [])
    assert llm.calls == 0 and claim.same_as == frozenset()


def test_a_restatement_confirms_instead_of_changing_or_disputing():
    old = text_fact("at once")
    claim = text_claim("without delay")
    assert run(claim, [old]).action != Action.CONFIRMED  # without the judge: another value
    claim.same_as = frozenset({old.id})
    d = run(claim, [old])
    assert d.action == Action.CONFIRMED and d.confirms.id == old.id and d.facts == []


def test_a_claim_that_can_hold_beside_a_fact_changes_nothing():
    old = text_fact("at once")
    claim = text_claim("after the call")
    assert run(claim, [old]).action == Action.SUPERSEDED  # without the judge: another value replaces it
    claim.compatible_with = frozenset({old.id})
    d = run(claim, [old])
    assert d.action == Action.ADDED and d.closes == [] and d.facts[0].value == "after the call"


def test_what_the_search_across_entities_judged_a_conflict_is_not_overruled_here():
    old = text_fact("before 08:00")
    claim = text_claim("before 07:30")
    claim.conflicts_with = frozenset({old.id})
    mark_overlap(answer((1, "compatible")), [claim], lambda subject: [old])
    assert claim.compatible_with == frozenset() and claim.same_as == frozenset()
