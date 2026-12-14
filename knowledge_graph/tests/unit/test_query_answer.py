"""The answer step: the post-check, one retry, the templated fallback, and what the LLM is shown."""

from datetime import date

from kg.llm.base import LLMError
from kg.llm.fake import FakeProvider
from kg.query.answer import Shown, check, line, listing, write_answer
from kg.query.schemas import Understanding
from tests.unit.test_query_select import vf

DAY = date(2026, 6, 1)
NOW = Shown("F1", vf("a", "17:00", attribute="freeze time", valid_from=date(2026, 5, 4)))
LATER = Shown("F2", vf("b", "16:30", attribute="freeze time", valid_from=date(2026, 7, 1)), later=True)


def test_a_statement_with_a_known_marker_passes():  # T-ANS-02
    assert check("The tour plan is frozen at 17:00 [F1].", [NOW]) == (None, ["F1"])
    assert check("17:00 [F1][F2], and 17:00 [F1, F2]", [NOW, LATER])[1] == ["F1", "F2"]


def test_a_marker_that_is_not_a_given_fact_is_rejected():  # T-ANS-02
    problem, _ = check("It is 17:00 [F1] and 18:00 [F7].", [NOW])
    assert "F7" in problem


def test_an_answer_that_cites_nothing_is_rejected():
    assert check("The tour plan is frozen.", [NOW])[0] == "no statement cites a fact"


def test_a_time_no_fact_contains_is_rejected():
    problem, _ = check("Frozen at 17:00 [F1], loading starts at 17:45.", [NOW])
    assert "17:45" in problem
    assert check("Frozen at 17.00 uhr: 17:00 [F1]", [NOW])[0] is None  # same time, other notation in the text


def test_the_llm_sees_scope_dates_status_and_whether_a_fact_has_started():  # T-TIME-02
    assert line(NOW, DAY) == ("[F1] freeze time 17:00 | scope: company-wide | since 2026-05-04 | rule, valid")
    assert line(LATER, DAY).endswith("| NOT YET IN FORCE on 2026-06-01")


def test_a_good_answer_is_returned_as_written():
    llm = FakeProvider(json_reply={"answerable": True, "answer": "Frozen at 17:00 [F1]."})
    assert write_answer(llm, "q", "ctx", [NOW], DAY) == ("Frozen at 17:00 [F1].", ["F1"]) and llm.calls == 1


def test_a_bad_answer_is_asked_for_again_once_with_the_reason():
    replies = iter([{"answerable": True, "answer": "Frozen at 18:00 [F1]."}, {"answerable": True, "answer": "At 17:00 [F1]."}])
    seen = []

    def reply(task, messages, schema):
        seen.append(messages)
        return next(replies)

    assert write_answer(FakeProvider(json_reply=reply), "q", "ctx", [NOW], DAY) == ("At 17:00 [F1].", ["F1"])
    assert "Rejected" in seen[1][-1]["content"] and "18:00" in seen[1][-1]["content"]


def test_two_bad_answers_fall_back_to_a_listing_of_the_facts():  # T-ANS-02
    llm = FakeProvider(json_reply={"answerable": True, "answer": "Frozen at 18:00."})
    text, cited = write_answer(llm, "q", "ctx", [NOW, LATER], DAY)
    assert llm.calls == 2 and cited == ["F1", "F2"]
    assert "freeze time 17:00" in text and "[F1]" in text and "Not yet in force on 2026-06-01: freeze time 16:30" in text


def test_facts_that_do_not_answer_the_question_give_no_answer_text():  # T-ANS-01
    llm = FakeProvider(json_reply={"answerable": False, "answer": ""})
    assert write_answer(llm, "q", "ctx", [NOW], DAY) == (None, [])


def test_a_provider_failure_still_gives_the_facts_not_an_error():
    def boom(task, messages, schema):
        raise LLMError("down")

    text, cited = write_answer(FakeProvider(json_reply=boom), "q", "ctx", [NOW], DAY)
    assert cited == ["F1"] and "[F1]" in text


def test_only_later_rules_are_listed_as_not_known_for_that_date():  # T-TIME-08
    text = listing([LATER], DAY)
    assert text.startswith("Not known for that date.") and "since 2026-07-01" in text


def test_the_understanding_reads_a_named_date_and_ignores_a_bad_one():
    base = dict(question_type="history", subjects=[], attributes=[], conditions=[], locations=[])
    assert Understanding(**base, date="2026-04-25").named_date() == date(2026, 4, 25)
    assert Understanding(**base, date="next week").named_date() is None
    assert Understanding(**base, date=None).named_date() is None


def test_only_the_open_points_that_concern_the_question_are_picked():  # T-ANS-07
    from kg.query.answer import pick_relevant
    items = [("F1", "The warehouse flags customs-hold orders orange."), ("F2", "Berlin has 27 vehicles.")]
    llm = FakeProvider(json_reply={"refs": ["[F1]", "F9"]})
    assert pick_relevant(llm, "How does Hamburg handle a customs hold?", items) == {"F1"}  # F9 was never offered
    assert pick_relevant(llm, "q", []) == set() and llm.calls == 1

    def boom(task, messages, schema):
        raise LLMError("down")

    assert pick_relevant(FakeProvider(json_reply=boom), "q", items) == {"F1", "F2"}  # a broken helper hides nothing


def test_an_answer_that_names_no_start_day_gets_the_start_days_of_the_cited_rules_added():  # T-ANS-06
    from kg.query.answer import mentions, start_note
    dated = Shown("F1", vf("a", "17:00", attribute="freeze time", valid_from=date(2026, 5, 4),
                           valid_from_precision="day"))
    older = Shown("F2", vf("b", "17:00", attribute="freeze time", valid_from=date(2026, 2, 9),
                           valid_from_precision="day"))
    undated = Shown("F3", vf("c", "17:00", attribute="freeze time"))
    assert start_note("Frozen at 17:00 [F1].", [dated], ["F1"]) == "Applies since 2026-05-04 [F1]."
    assert start_note("Frozen at 17:00 [F1][F2][F3].", [dated, older, undated], ["F1", "F2", "F3"]) == (
        "Applies since 2026-02-09 [F2], since 2026-05-04 [F1].")
    for said in ("Frozen at 17:00 since 4 May 2026 [F1].", "Seit 04.05.2026 um 17:00 [F1].", "Since 2026-05-04: 17:00 [F1]."):
        assert start_note(said, [dated], ["F1"]) == ""
    assert start_note("Frozen [F3].", [undated], ["F3"]) == ""  # no start day known: nothing to add
    assert mentions("from May 4", date(2026, 5, 4)) and not mentions("from 14 May", date(2026, 5, 4))
