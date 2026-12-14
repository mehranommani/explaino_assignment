"""What the six real sources leave in the graph, checked against the documented cases (assignment cases C1-C10,
kind, time, scope, permissions). Runs on the graph the `company` fixture loads once, before any later source is
ingested (this module sorts before test_unseen_e2e). The sources are not published: without data/ it is skipped."""

import pytest

from kg.graph.vocabulary import Kind
from tests.e2e import real_world as rw

pytestmark = [pytest.mark.e2e, pytest.mark.slow]

DRIVER = "Truck Driver"


@pytest.fixture(scope="module")
def head(company):
    client, _ = company
    return rw.export(client)


def sources_of(f):
    return {s["source_id"] for s in f["sources"]}


def find(head, *words, **where):
    return rw.facts_with(None, *words, data=head, **where)


def relations(head, kind, *, source=None):
    facts = {f["id"]: f for f in head["facts"]}
    return [(facts[r["from_id"]], facts.get(r["to_id"])) for r in head["relationships"]
            if r["type"] == kind and r["from_id"] in facts]


def test_a_value_changed_by_the_head_supersedes_the_old_one_from_the_day_before(head):  # T-ING-05, T-ING-06, T-TIME-01
    assert find(head, "17:30", status="superseded", valid_to="2026-05-03"), "the old freeze time ends the day before"
    assert find(head, "17:00", status="valid", valid_from="2026-05-04"), "the new one starts on the decision day"
    for word in ("draft", "driver app"):
        assert find(head, word, status="superseded"), f"the {word} time changed with the freeze"
    replaced = relations(head, "REPLACES")
    assert any("17:00" in new["statement"] and old and "17:30" in old["statement"] for new, old in replaced), replaced


def test_what_is_stated_again_is_confirmed_by_more_sources_not_duplicated(head):  # T-ING-02, T-ING-03, T-ING-07, T-ATOM-03
    cutoff = find(head, "order cut-off", "15:00", status="valid")
    assert any({"DOC-01", "DOC-02"} <= sources_of(f) for f in cutoff), "one fact with both documents as sources"
    assert not find(head, "order cut-off", "15:00", status="superseded")


def test_a_driver_who_describes_what_he_does_adds_practices_and_changes_no_rule(head):  # T-ING-08, T-ING-09, T-KIND-01
    practices = find(head, "hotline", kind="practice", status="valid", stated_by_role=DRIVER)
    assert practices and all(sources_of(f) == {"INT-04"} for f in practices)
    deviating = {f["id"] for f, _ in relations(head, "DEVIATES_FROM")}
    assert any(f["id"] in deviating for f in practices), "the practice points at the rule it differs from"
    assert not [f for f in head["facts"] if f["status"] == "superseded" and "INT-04" in sources_of(f)]


def test_a_rule_a_driver_states_against_a_rule_is_disputed_and_the_rule_stays(head):  # T-ING-08
    disputed = [f for f in head["facts"] if f["status"] == "disputed" and sources_of(f) == {"INT-04"}]
    assert disputed and all(f["stated_by_role"] == DRIVER and f["kind"] == "rule" for f in disputed)
    held = relations(head, "CONFLICTS_WITH")
    assert any(a in disputed and b and b["status"] == "valid" for a, b in held), held


def test_a_new_thing_the_head_describes_is_added_with_a_month_start(head):  # T-ING-10, T-TIME-05
    debrief = find(head, "debrief", kind="practice", status="valid", valid_from="2026-04-01")
    assert debrief and {f["valid_from_precision"] for f in debrief} == {"month"}
    assert {f["scope"] for f in debrief} == {"company-wide"} and all("INT-02" in sources_of(f) for f in debrief)


def test_an_approved_exception_is_stored_with_its_place_and_what_it_deviates_from(head):  # T-ING-11, T-ING-12
    cutoff = find(head, "port container", "12:00", kind="rule", status="valid")
    assert cutoff and cutoff[0]["scope"].startswith("Hamburg")
    assert any(f["id"] == cutoff[0]["id"] and old and "15:00" in old["statement"] for f, old in relations(head, "EXCEPTION_TO"))
    places = {f["scope"].split(" · ")[0] for f, _ in relations(head, "EXCEPTION_TO") if f["status"] == "valid"}
    assert {"Munich", "Hamburg", "Frankfurt", "Berlin"} <= places


def test_a_proposal_waits_for_the_head_and_the_old_rule_stays(head):  # T-ING-13
    proposed = find(head, "CR-2026-031", status="proposed")
    assert proposed and {f["approval_state"] for f in proposed} == {"pending"}
    assert all(f["approval_required_from"] for f in proposed)
    assert find(head, "dock", "10 minutes", status="valid") and not find(head, "dock", "10 minutes", status="superseded")


def test_a_changed_freeze_lists_what_depends_on_it(company):  # T-ING-16
    affected = company[1]["INT-02"]["affected"]
    assert len(affected) >= 5 and all(a.get("name") for a in affected)


def test_the_driver_sees_nothing_of_the_restricted_interviews(company, head):  # T-ING-17, T-PERM-08, T-PERM-09
    client, _ = company
    for role in (DRIVER, "Driver"):
        seen = rw.export(client, role, "Berlin")
        assert {s["id"] for s in seen["sources"]} == {"DOC-01", "DOC-02", "INT-01", "INT-02"}
        assert not [f for f in seen["facts"] if sources_of(f) & {"INT-03", "INT-04"}]
        assert "half an hour" not in str(seen).lower()
    restricted = [f for f in head["facts"] if sources_of(f) <= {"INT-03", "INT-04"}]
    assert restricted, "the Head sees them"
    chief_only = rw.export(client, "Warehouse Manager", "Frankfurt")
    assert any("INT-03" in sources_of(f) for f in chief_only["facts"])
    assert not rw.export(client, "Customer", "Berlin")["facts"], "an unknown role sees nothing"


def test_what_people_do_is_a_practice_with_a_named_speaker_and_place(head):  # T-KIND-01, T-KIND-02, T-KIND-03, T-TIME-13
    monday = find(head, "delayed monday", kind="practice", status="valid")
    assert monday and monday[0]["scope"].startswith("Munich") and "not an approved rule" in monday[0]["authority"]
    flag = find(head, "orange flag", kind="practice", status="valid")
    assert flag and {sources_of_f for f in flag for sources_of_f in sources_of(f)} == {"INT-03"}
    assert flag[0]["valid_from"] is None and flag[0]["valid_from_precision"] == "unknown" and flag[0]["known_since"]
    lanes = find(head, "clarification area", kind="rule", status="valid")
    assert lanes and lanes[0]["scope"] == "Hamburg"


def test_the_first_time_of_a_value_is_the_document_date_and_confirming_keeps_it(head):  # T-TIME-09, T-TIME-10, T-TIME-12
    both = find(head, "order cut-off time is 15:00", status="valid")
    assert both and both[0]["valid_from"] == "2026-02-01"
    only_doc02 = find(head, "order cut-off for delivery on the next working day", status="valid")
    assert only_doc02 and only_doc02[0]["valid_from"] == "2026-02-09"
    since = find(head, "driver app", "17:30", "since the beginning of the month", status="valid")
    assert since and since[0]["valid_from"] == "2026-05-01" and since[0]["valid_from_precision"] == "month"


def test_the_recorded_day_is_when_it_was_ingested_not_when_it_starts(head):  # T-TIME-07
    days = {f["recorded_on"] for f in head["facts"]}
    assert len(days) == 1 and all(f["valid_from"] != f["recorded_on"] for f in find(head, "17:30", status="superseded"))


def test_the_gate_keeps_examples_and_small_talk_out_of_the_graph(company):  # T-GATE-01, T-GATE-02, T-GATE-03, T-GATE-04
    client, _ = company
    data = rw.export(client)
    all_text = " ".join([e["name"] for e in data["entities"]] + [f["statement"] for f in data["facts"]]).lower()
    for example in ("kupferkessel", "pfefferminz", "rosenheim"):
        assert example not in all_text, example
    for sid in ("DOC-01", "DOC-02", "INT-01", "INT-04"):
        assert any(d["type"] in ("example", "counterfactual", "anecdote", "small_talk") for d in _dropped(client, sid)), sid


def _dropped(client, source_id):
    r = client.get(f"/graph/sources/{source_id}/dropped", params={"role": rw.HEAD})
    assert r.status_code == 200, r.text
    return r.json()["dropped"]


def entity(head, name):
    return next((e for e in head["entities"] if e["name"].lower() == name.lower()), None)


def test_every_label_of_the_data_model_reads_back(company, head):  # T-LBL-01, T-LBL-02, T-LBL-03, T-LBL-04, T-EXP-17
    client, _ = company
    full = client.get("/graph/export", params={"role": rw.HEAD, "include_content": "true"}).json()
    assert {e["kind"] for e in full["entities"]} >= {"person", "role", "location", "process", "step", "rule_class",
                                                       "decision_note", "change_request", "condition"}
    assert all(e["id"] and e["name"] for e in full["entities"])
    facts = full["facts"]
    assert {"valid", "superseded", "disputed", "proposed"} <= {f["status"] for f in facts}
    assert {"rule", "practice"} == {f["kind"] for f in facts}
    assert all(f["authority"] and f["sources"] and all(s["passage"] for s in f["sources"]) for f in facts)
    assert any(f["approval_state"] == "pending" and f["approval_required_from"] for f in facts)
    assert any(f["valid_from_precision"] == "month" for f in facts) and any(f["known_since"] for f in facts)
    assert {s["id"] for s in full["sources"]} == {"DOC-01", "DOC-02", "INT-01", "INT-02", "INT-03", "INT-04"}
    assert all(s["content"] and s["ingested_on"] and s["date"] for s in full["sources"])
    assert _dropped(client, "DOC-01"), "what the gate left out is kept per source"
    by_id = {f["id"]: f for f in facts}
    newer = {r["to_id"]: r["from_id"] for r in full["relationships"] if r["type"] == "REPLACES"}
    old = next(f for f in facts if f["status"] == "superseded" and f["id"] in newer)
    assert by_id[newer[old["id"]]]["status"] == "valid", "replaced by: follow REPLACES backwards"
    assert any(r["type"] == "DEPENDS_ON" for r in full["relationships"]), "affects: follow DEPENDS_ON"


def test_only_the_fixed_kinds_exist_and_different_roles_stay_apart(head):  # T-KIND-08, T-RES-16
    assert {e["kind"] for e in head["entities"]} <= {k.value for k in Kind}
    assert not [e for e in head["entities"] if e["proposed_kind"]]
    roles = {e["name"] for e in head["entities"] if e["kind"] == "role"}
    assert {"Truck Driver", "Transport Dispatcher", "Dispatch Team Lead", "Warehouse Manager", "Head of Logistics"} <= roles
    assert len({e["id"] for e in head["entities"] if e["kind"] == "role" and e["name"] in roles}) == len(roles)


def test_the_policy_is_read_from_the_governance_document(head):  # T-POL-15
    def holders(cls, attribute):
        return {f["value"] for f in head["facts"] if f["subject"].lower() == cls and f["attribute"] == attribute
                and f["status"] == "valid"}

    assert "Head of Logistics" in holders("company-wide rule", "may be changed by")
    assert "Dispatch Team Lead" not in holders("company-wide rule", "may be changed by")
    assert "Dispatch Team Lead" in holders("company-wide rule", "may be proposed by")
    assert "Head of Logistics" in holders("location exception", "approved by")
    assert "decision note" in holders("location exception", "changed via")


def test_a_statement_with_a_day_word_confirms_the_new_value_and_a_first_name_finds_the_person(head):  # T-GATE-05, T-GATE-06, T-TIME-06
    freeze = [f for f in find(head, "17:00", status="valid") if "freeze" in f["statement"].lower()]
    assert any({"INT-02", "INT-03"} <= sources_of(f) for f in freeze), "INT-03 only repeats the new time"
    assert any(f["valid_from"] == "2026-05-04" for f in freeze)
    tomasz = entity(head, "Tomasz Wieczorek")
    roles = {r["to_id"] for r in head["relationships"] if r["type"] == "HAS_ROLE" and r["from_id"] == tomasz["id"]}
    assert entity(head, "Dispatch Team Lead")["id"] in roles


def test_the_chapter_of_the_planning_steps_gives_four_facts(head):  # T-ATOM-01
    for words in (("draft", "15:00"), ("freeze", "17:30"), ("loading list", "warehouse"), ("driver app",)):
        assert find(head, *words, kind="rule"), words


def test_a_german_question_gets_a_german_answer(company):  # T-QRY-13
    client, _ = company
    answer = rw.ask(client, "Wann wird der Tourenplan eingefroren?", "Dispatch Team Lead", "Munich", "2026-06-01")["answer"]
    assert "17:00" in answer and any(w in answer.lower() for w in ("wird", "uhr", "eingefroren", "der ", "ab "))
