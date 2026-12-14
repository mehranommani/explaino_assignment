"""GET /graph/export, /graph/facts and /graph/sources/{id}/dropped against Neo4j. The made-up company of
query_world.py is written by the real ingest pipeline; its Chief stands in for the Head of Logistics and
may read dropped lists. The ids that matter are ZZ-TEST-*, so a graph that also holds other data does not
change what is asserted."""

import pytest
from fastapi.testclient import TestClient

from kg.api import create_app
from kg.graph.repository import GraphRepository
from kg.ingest.pipeline import Ingestor
from kg.ingest.schemas import ExtractionResult
from kg.llm.fake import FakeProvider
from tests.integration.query_world import BERLIN, DRIVER, FREEZE, OPEN_TALK, SECRET_TALK
from tests.integration.scripted import CHIEF, TODAY, P

pytestmark = pytest.mark.integration

PLANNER = P + "Planner"
OPEN_SOURCES = {"ZZ-TEST-GOV", "ZZ-TEST-DOC", "ZZ-TEST-HEAD", "ZZ-TEST-LOC", "ZZ-TEST-PRAC"}
CHIEF_ONLY = {"ZZ-TEST-SEC", "ZZ-TEST-CR", "ZZ-TEST-DRV"}


@pytest.fixture
def client(world, driver):
    def make(d):
        return Ingestor(GraphRepository(d), FakeProvider(), today=lambda: TODAY,
                        extract=lambda parsed: ExtractionResult(claims=[]))

    with TestClient(create_app(make, admin_roles=[CHIEF, PLANNER])) as c:
        yield c


def export(client, role, **params):
    r = client.get("/graph/export", params={"role": role, **params})
    assert r.status_code == 200
    return r.json()


def zz(items, key="id"):
    return {i[key] for i in items if str(i[key]).startswith("ZZ-TEST")}


def test_the_export_for_a_driver_has_no_chief_only_source_or_fact(client):  # T-PERM-08
    r = client.get("/graph/export", params={"role": DRIVER, "location": BERLIN})
    data = r.json()
    assert zz(data["sources"]) == OPEN_SOURCES and data["reader"] == {"role": DRIVER, "location": BERLIN, "known": True}
    for hidden in (*CHIEF_ONLY, "The secret plan starts", "16:30", OPEN_TALK.statement, SECRET_TALK.statement):
        assert hidden not in r.text, hidden
    assert data["facts"] and all(f["sources"] for f in data["facts"])
    assert {s["source_id"] for f in data["facts"] for s in f["sources"]} <= {s["id"] for s in data["sources"]}


def test_the_export_for_the_chief_holds_every_node_and_edge_of_the_company(client, repo):  # T-PERM-08
    data = export(client, CHIEF)
    assert zz(data["sources"]) == OPEN_SOURCES | CHIEF_ONLY
    in_zz = {r["fact_id"] for r in repo.fact_sources([f.id for f in repo.all_facts()]) if r["source_id"].startswith("ZZ-TEST")}
    assert in_zz and in_zz <= {f["id"] for f in data["facts"]}
    entities = {e.id for e in repo.all_entities() if "zz" in e.id}
    assert entities and entities <= {e["id"] for e in data["entities"]}
    mine = in_zz | entities | OPEN_SOURCES | CHIEF_ONLY
    edges = {(r["type"], r["from_id"], r["to_id"]) for r in repo.all_relationships()
             if r["from_id"] in mine and r["to_id"] in mine}
    assert edges and edges <= {(r["type"], r["from_id"], r["to_id"]) for r in data["relationships"]}


def test_what_names_a_hidden_source_is_blanked_for_the_driver_and_kept_for_the_chief(client):  # T-PERM-08
    def secret_plan(role):
        return next(e for e in export(client, role)["entities"] if e["name"] == P + "Secret plan")

    assert secret_plan(DRIVER)["created_by_source"] is None and secret_plan(CHIEF)["created_by_source"] == "ZZ-TEST-SEC"
    assert not {r["properties"].get("source_id") for r in export(client, DRIVER)["relationships"]} & CHIEF_ONLY


def test_the_text_of_a_source_comes_only_when_asked_and_only_for_visible_sources(client):  # T-PERM-08
    assert all(s["content"] is None for s in export(client, CHIEF)["sources"])
    chief = {s["id"]: s["content"] for s in export(client, CHIEF, include_content="true")["sources"]}
    assert chief["ZZ-TEST-SEC"] == "text of ZZ-TEST-SEC"
    driver = {s["id"]: s["content"] for s in export(client, DRIVER, include_content="true")["sources"]}
    assert "ZZ-TEST-SEC" not in driver and driver["ZZ-TEST-HEAD"] == "text of ZZ-TEST-HEAD"


def test_an_unknown_role_gets_an_empty_export(client):  # T-PERM-02
    data = export(client, "Nobody Known")
    assert data["reader"]["known"] is False
    assert data["entities"] == data["facts"] == data["sources"] == data["relationships"] == []


def test_the_export_needs_a_role(client):
    assert client.get("/graph/export").status_code == 422
    assert client.get("/graph/export", params={"role": ""}).status_code == 422


def test_the_listing_is_filtered_by_entity_status_kind_and_date(client):  # T-PERM-08
    def listing(role, **params):
        r = client.get("/graph/facts", params={"role": role, **params})
        assert r.status_code == 200
        return r.json()

    chief = listing(CHIEF, entity=FREEZE)
    assert chief["count"] == len(chief["facts"]) and {f["subject"] for f in chief["facts"]} == {FREEZE}
    assert {"valid", "superseded", "disputed", "proposed"} <= {f["status"] for f in chief["facts"]}
    assert {f["status"] for f in listing(CHIEF, entity=FREEZE, status="proposed")["facts"]} == {"proposed"}
    assert {f["kind"] for f in listing(CHIEF, entity=FREEZE, kind="practice")["facts"]} == {"practice"}
    old = listing(CHIEF, entity=FREEZE, as_of="2026-04-25")["facts"]
    assert {f["value"] for f in old if f["kind"] == "rule" and f["status"] != "proposed"} == {"17:30"}
    driver = listing(DRIVER, entity=FREEZE)
    assert 0 < driver["count"] < chief["count"] and not {f["status"] for f in driver["facts"]} & {"disputed", "proposed"}
    assert all(s["source_id"] in OPEN_SOURCES for f in driver["facts"] for s in f["sources"])
    assert listing(DRIVER, entity=P + "Secret plan")["count"] == 0 and listing(CHIEF, entity=P + "Secret plan")["count"] == 1


def test_the_listing_rejects_bad_filters_and_unknown_entities(client):
    assert client.get("/graph/facts", params={"role": CHIEF, "status": "maybe"}).status_code == 422
    assert client.get("/graph/facts", params={"role": CHIEF, "kind": "habit"}).status_code == 422
    assert client.get("/graph/facts", params={"role": CHIEF, "as_of": "soon"}).status_code == 422
    assert client.get("/graph/facts", params={"role": CHIEF, "entity": "No such thing"}).status_code == 404


def test_the_location_of_the_reader_changes_nothing_a_reader_may_see(client):  # T-PERM-08
    assert export(client, DRIVER, location=BERLIN)["facts"] == export(client, DRIVER)["facts"]


def test_the_dropped_list_goes_to_admins_who_may_see_the_source(client):  # T-PERM-08
    chief = client.get("/graph/sources/ZZ-TEST-SEC/dropped", params={"role": CHIEF})
    assert chief.status_code == 200 and chief.json()["source_id"] == "ZZ-TEST-SEC"
    assert [d["statement"] for d in chief.json()["dropped"]] == [SECRET_TALK.statement]
    assert chief.json()["dropped"][0]["type"] == "small_talk"
    planner = client.get("/graph/sources/ZZ-TEST-HEAD/dropped", params={"role": PLANNER})
    assert [d["statement"] for d in planner.json()["dropped"]] == [OPEN_TALK.statement]


def test_the_dropped_list_is_refused_to_other_roles_and_hidden_from_admins_who_cannot_see_the_source(client):  # T-PERM-08
    assert client.get("/graph/sources/ZZ-TEST-HEAD/dropped", params={"role": DRIVER}).status_code == 403
    assert client.get("/graph/sources/ZZ-TEST-HEAD/dropped", params={"role": "Nobody Known"}).status_code == 403
    assert client.get("/graph/sources/ZZ-TEST-SEC/dropped", params={"role": PLANNER}).status_code == 404
    assert client.get("/graph/sources/ZZ-TEST-MISSING/dropped", params={"role": CHIEF}).status_code == 404
