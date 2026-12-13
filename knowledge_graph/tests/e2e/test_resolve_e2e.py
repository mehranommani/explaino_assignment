"""Real-LLM entity judge on realistic names (costs a few cents). Needs Neo4j and an EMPTY graph:
the test entities are removed afterwards. Run: pytest -m e2e tests/e2e/test_resolve_e2e.py"""

from datetime import date

import pytest
from neo4j import GraphDatabase

from kg.config import get_settings
from kg.graph.models import Source
from kg.graph.repository import GraphRepository
from kg.graph.schema import ensure_schema
from kg.ingest.resolve import Mention, Resolver
from kg.llm.azure_openai import AzureOpenAIProvider

pytestmark = pytest.mark.e2e


@pytest.fixture
def world():
    s = get_settings()
    driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    ensure_schema(driver)
    repo = GraphRepository(driver)
    if repo._run("MATCH (n:Entity) RETURN count(n) AS c")[0]["c"]:
        pytest.skip("the graph holds data; this test needs an empty one")
    resolver = Resolver(repo, AzureOpenAIProvider(s), today=lambda: date(2026, 12, 13))
    yield resolver
    repo._run("MATCH (n:Entity) DETACH DELETE n")
    driver.close()


def src(location="Hamburg"):
    return Source(id="E2E-1", kind="interview_transcript", author="Max Muster", role="Warehouse Manager",
                  location=location, date=date(2026, 5, 6))


def seed(r, name, kind, description="", aliases=()):
    return r.one(Mention(name, kind, description, tuple(aliases)), src())


def test_descriptive_paraphrase_resolves_to_the_named_thing(world):  # T-GATE-07
    bridge = seed(world, "Köhlbrand bridge", "location", "The large bridge over the Elbe at the Hamburg port")
    seed(world, "Dock slot", "step", "Time window a truck may use a dock door")
    got = world.one(Mention("that big bridge at the port", "location",
                            context="Wind: when it is windy, trucks may not cross that big bridge at the port"),
                    src("Berlin"))
    assert got.id == bridge.id and "that big bridge at the port" in got.aliases


def test_other_words_for_the_same_step(world):  # T-ING-02
    freeze = seed(world, "Tour plan freeze", "step", "The moment the day's tour plan is closed for changes",
                  ["freeze"])
    got = world.one(Mention("the plan is fixed", "step", context="The plan is fixed at half past five"), src())
    assert got.id == freeze.id


def test_related_but_different_things_stay_apart(world):
    order = seed(world, "Order cut-off", "rule", "Latest time an order for next-day delivery may enter the TMS")
    freight = world.one(Mention("Freight cut-off of the night shuttle", "rule",
                                description="Latest time freight must be ready for the night shuttle"), src())
    assert freight.id != order.id


def test_condition_names(world):  # port orders == port container orders, retail orders differ
    port = seed(world, "port container orders", "condition", "Orders for containers going to or from the Hamburg terminals")
    same = world.one(Mention("port orders", "condition", context="the cut-off for port orders is 12:00"), src())
    retail = world.one(Mention("retail orders", "condition", context="retail orders are planned for the night"), src())
    assert same.id == port.id and retail.id != port.id


def test_attribute_wording(world):
    freeze = seed(world, "Tour plan freeze", "step")
    world.repo._run("MERGE (f:Fact {id: 'fact:e2e'}) SET f.attribute = 'freeze time' "
                    "WITH f MATCH (e:Entity {id: $id}) MERGE (f)-[:ABOUT]->(e)", id=freeze.id)
    try:
        out = world.resolve_attributes([(freeze.id, "Tour plan freeze", "time of freeze"),
                                        (freeze.id, "Tour plan freeze", "who approves the freeze")])
    finally:
        world.repo._run("MATCH (f:Fact {id: 'fact:e2e'}) DETACH DELETE f")
    assert out[(freeze.id, "time of freeze")] == "freeze time"
    assert out[(freeze.id, "who approves the freeze")] == "who approves the freeze"
