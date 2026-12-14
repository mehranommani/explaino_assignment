"""Sources the service has never seen (tests/fixtures/unseen, all invented, dated after the six real ones):
a new role at a new location, an e-mail, a new document version, a governance change, an approval, a removal
and an image. Nothing in the code or the vocabulary knows them.
Loads the six real sources first, so it needs data/ and an empty graph; slow and not free the first time."""

import pytest

from tests.e2e import real_world as rw

pytestmark = [pytest.mark.e2e, pytest.mark.slow]

HEAD = rw.HEAD
SKETCH = {"source_id": "SKETCH-01", "type": "process_sketch", "date": "2026-07-20", "author": "Marta Winkler",
          "role": "Yard Coordinator", "location": "Leipzig", "visible_to": "all employees",
          "title": "Leipzig gate check-in sketch"}


@pytest.fixture(scope="module")
def world(company):
    client, _ = company
    reports = {sid: rw.ingest_file(client, path) for sid, path in rw.sources_in(rw.UNSEEN)}
    reports["SKETCH-01"] = rw.ingest_file(client, rw.UNSEEN / "SKETCH-01_leipzig_gate_sketch.png", **SKETCH)
    return client, reports


export, facts_with, ask = rw.export, rw.facts_with, rw.ask


def test_a_new_role_at_a_new_location_becomes_entities_without_code_changes(world):
    client, reports = world
    data = export(client)
    names = {e["name"].lower() for e in data["entities"]}
    assert any("yard coordinator" in n for n in names), "the new role"
    assert any("leipzig" in n for n in names), "the new location"
    assert reports["INT-05"]["added"], "what the Yard Coordinator describes is new knowledge"
    assert reports["INT-05"]["confirmed"], "what repeats a known rule is confirmed, not added again"
    checkin = facts_with(client, "terminal", "30 minutes")
    assert checkin and all(f["status"] == "valid" for f in checkin)
    assert "INT-05" in {s["source_id"] for f in checkin for s in f["sources"]}


def test_an_email_is_a_source_like_any_other(world):
    client, reports = world
    assert reports["MAIL-01"]["superseded"], reports["MAIL-01"]
    new = facts_with(client, "customer service", "07:30", status="valid")
    old = facts_with(client, "customer service", "08:00", status="superseded")
    assert new and old
    assert {f["valid_from"] for f in new} == {"2026-06-15"} and {f["valid_to"] for f in old} == {"2026-06-14"}
    assert {f["stated_by_role"] for f in new} == {HEAD}


def test_a_new_document_version_changes_the_values_it_names_from_its_effective_date(world):
    client, reports = world
    assert reports["DOC-01-v3.3"]["superseded"], reports["DOC-01-v3.3"]
    new = facts_with(client, "vehicle", "13:30", status="valid")
    old = facts_with(client, "vehicle", "14:00", status="superseded")
    assert new and old and {f["valid_from"] for f in new} == {"2026-07-01"} and {f["valid_to"] for f in old} == {"2026-06-30"}
    assert facts_with(client, "driver app", "17:15", status="valid") and facts_with(client, "driver app", "17:30", status="superseded")
    versions = {s["id"]: s for s in export(client)["sources"]}
    assert versions["DOC-01-v3.3"]["replaces"] == "DOC-01"
    question = "By when must a Dispatch Team Lead request a vehicle from another location for the next day?"
    before = ask(client, question, "Dispatch Team Lead", "Munich", "2026-06-25")
    after = ask(client, question, "Dispatch Team Lead", "Munich", "2026-07-02")
    assert "14:00" in before["answer"] and "13:30" in after["answer"]


def test_a_grant_that_lists_one_role_as_proposer_and_changer_keeps_only_the_weaker_right(world):
    """Known limit: the update lets the Dispatch Team Lead propose new exceptions and change the values of
    approved ones. One rule class cannot hold both rights, so only the weaker one is kept and MAIL-02 changes nothing."""
    client, reports = world
    dropped = [d for d in reports["DOC-02-v2.1"]["dropped"] if d["type"] == "governance"]
    assert any("proposer too" in d["reason"] for d in dropped), dropped
    assert not reports["MAIL-02"]["superseded"] and not reports["MAIL-02"]["ended"]
    assert facts_with(client, "berlin", "18 stops", kind="rule", status="valid"), "the approved Berlin exception still stands"
    assert not facts_with(client, "berlin", "20 stops", kind="rule", status="valid")


def test_an_approval_puts_a_pending_change_into_force(world):
    client, reports = world
    assert reports["LOG-2026-014"]["superseded"], reports["LOG-2026-014"]
    proposal = facts_with(client, "dock", approval_ref="CR-2026-031")
    assert proposal and proposal[0]["approval_state"] == "approved"
    new = facts_with(client, "dock", "20 minutes", status="valid")
    assert new and new[0]["valid_from"] == "2026-06-08"
    after = ask(client, "When must drivers be at the dock in Hamburg?", "Truck Driver", "Hamburg", "2026-06-10")
    assert "20" in after["answer"]


def test_a_removal_ends_a_fact_and_keeps_it_in_history(world):
    client, reports = world
    assert reports["LOG-2026-016"]["ended"], reports["LOG-2026-016"]
    ended = facts_with(client, "debrief", status="ended")
    seen = [(f["statement"][:80], f["kind"], f["status"], f["valid_to"]) for f in facts_with(client, "debrief")]
    assert ended and {f["valid_to"] for f in ended} == {"2026-07-16"}, (reports["LOG-2026-016"]["ended"], seen)
    still = ask(client, "Is there a Friday tour debrief?", "Dispatcher", "Munich", "2026-07-10")
    assert "debrief" in still["answer"].lower() and (still["facts"] or still["open_points"])
    gone = ask(client, "Is there a Friday tour debrief?", "Dispatcher", "Munich", "2026-07-20")
    assert any("no friday tour debrief" in f["statement"].lower() for f in gone["facts"]), "the decision itself is the answer"
    assert not [p for p in gone["open_points"] if "debrief" in p["statement"].lower()], "the ended practice is not held any more"


def test_an_image_is_read_like_a_document(world):
    client, reports = world
    assert reports["SKETCH-01"]["added"] or reports["SKETCH-01"]["confirmed"]
    door = facts_with(client, "door 2", "pharma")
    assert door and door[0]["confidence"] < 1.0
    assert "SKETCH-01" in {s["source_id"] for f in door for s in f["sources"]}
