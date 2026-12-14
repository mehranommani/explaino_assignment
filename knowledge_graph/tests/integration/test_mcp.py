"""The MCP tools against Neo4j, over the made-up company of query_world.py: an agent acting as one reader sees what
that reader may see and nothing else. The tools run in-process through an in-memory MCP session, so the protocol
(tool list, input schemas, errors) is part of what is tested."""

import datetime as dt

import anyio
import pytest
from mcp.shared.memory import create_connected_server_and_client_session as connected

from kg.export.service import Exporter
from kg.mcp_server import build_server
from kg.query.schemas import QueryRequest, QueryResponse
from tests.integration.query_world import BERLIN, DRIVER, FREEZE
from tests.integration.scripted import CHIEF, P

pytestmark = pytest.mark.integration

TOOLS = {"find_entities", "get_entity", "get_facts", "traverse", "get_history", "ask"}


class StubQuerier:
    def __init__(self):
        self.seen: list[QueryRequest] = []

    def ask(self, request: QueryRequest) -> QueryResponse:
        self.seen.append(request)
        return QueryResponse(answer="stub", as_of=request.as_of or dt.date(2026, 12, 14), facts=[], open_points=[])


@pytest.fixture
def querier():
    return StubQuerier()


@pytest.fixture
def agent(world, repo, querier):
    """call(tool, **arguments) -> structured result; a tool error raises AssertionError with its text."""
    server = build_server(Exporter(repo, [CHIEF]), querier)

    def call(tool, **arguments):
        async def go():
            async with connected(server._mcp_server) as client:
                return await client.call_tool(tool, arguments)

        result = anyio.run(go)
        text = " ".join(getattr(c, "text", "") for c in result.content)
        assert not result.isError, text
        return result.structuredContent

    call.server = server
    return call


def statements(listing):
    return {f["statement"] for f in listing["facts"]}


def test_the_tools_are_curated_and_each_needs_a_reader(agent):  # T-PERM-08
    async def go():
        async with connected(agent.server._mcp_server) as client:
            return (await client.list_tools()).tools

    tools = anyio.run(go)
    assert {t.name for t in tools} == TOOLS
    assert all("role" in t.inputSchema["required"] for t in tools), "a tool without a reader would see everything"
    assert not [t for t in tools if "cypher" in t.name.lower() or "query" in t.name.lower()]


def test_get_facts_hides_what_only_the_chief_may_see(agent):  # T-PERM-08
    driver = agent("get_facts", entity_id=FREEZE, role=DRIVER, location=BERLIN)
    chief = agent("get_facts", entity_id=FREEZE, role=CHIEF)
    assert "The tour plan is frozen at 17:00" in statements(driver)
    assert not {"proposed", "disputed"} & {f["status"] for f in driver["facts"]}
    assert not any("16:30" in s for s in statements(driver))
    assert {"proposed", "disputed"} <= {f["status"] for f in chief["facts"]}
    assert any("16:30" in s for s in statements(chief))


def test_get_facts_can_ask_for_a_day_and_a_kind(agent):
    on_day = agent("get_facts", entity_id=FREEZE, role=DRIVER, as_of="2026-04-01")
    assert {f["valid_from"] for f in on_day["facts"]} == {"2026-03-01"} and statements(on_day) == {"The tour plan is frozen at 17:30"}
    practices = agent("get_facts", entity_id=FREEZE, role=DRIVER, kind="practice")
    assert practices["count"] and {f["kind"] for f in practices["facts"]} == {"practice"}


def test_traverse_lists_what_depends_on_a_fact_and_hides_what_the_reader_cannot_see(agent):  # T-PERM-08
    def dependants(role):
        freeze_facts = agent("get_facts", entity_id=FREEZE, role=role)["facts"]
        found = set()
        for f in freeze_facts:
            walk = agent("traverse", from_id=f["id"], relationship="DEPENDS_ON", direction="in", role=role)
            assert walk["count"] == len(walk["neighbours"])
            found |= {n["fact"]["statement"] for n in walk["neighbours"] if n["fact"]}
        return found

    assert "The loading list goes out at the freeze" in dependants(DRIVER)
    assert "The secret plan starts at the freeze" not in dependants(DRIVER)
    assert {"The loading list goes out at the freeze", "The secret plan starts at the freeze"} <= dependants(CHIEF)


def test_traverse_follows_the_structure_between_entities(agent):
    step = agent("find_entities", name=P + "Tour freeze", role=DRIVER)["entities"][0]
    walk = agent("traverse", from_id=step["id"], relationship="part_of", role=DRIVER)
    assert [n["entity"]["name"] for n in walk["neighbours"]] == [P + "Route planning"]


def test_get_history_shows_the_line_of_values_and_stops_at_what_is_hidden(agent):  # T-PERM-08
    current = next(f for f in agent("get_facts", entity_id=FREEZE, role=DRIVER, as_of="2026-12-14")["facts"]
                   if f["kind"] == "rule")
    history = agent("get_history", fact_id=current["id"], role=DRIVER)
    assert [f["value"] for f in history["facts"]] == ["17:30", "17:00"]
    assert [(r["type"], r["from_id"]) for r in history["relationships"]] == [("REPLACES", current["id"])]
    assert not [r for r in history["related"] if r["fact"]["status"] in ("proposed", "disputed")]
    chief_only = next(f for f in agent("get_facts", entity_id=FREEZE, role=CHIEF)["facts"] if f["status"] == "proposed")
    with pytest.raises(AssertionError, match="no fact"):
        agent("get_history", fact_id=chief_only["id"], role=DRIVER)
    assert [f["id"] for f in agent("get_history", fact_id=chief_only["id"], role=CHIEF)["facts"]] == [chief_only["id"]]


def test_an_unknown_reader_sees_nothing_and_an_unknown_id_is_an_error(agent):  # T-PERM-07
    assert agent("find_entities", name="freeze", role="Nobody")["count"] == 0
    assert agent("get_facts", entity_id=FREEZE, role="Nobody")["count"] == 0
    with pytest.raises(AssertionError, match="no entity"):
        agent("get_entity", entity_id="ent:step:does-not-exist", role=DRIVER)
    with pytest.raises(AssertionError, match="unknown relationship"):
        agent("traverse", from_id="ent:step:x", relationship="LIKES", role=DRIVER)


def test_ask_passes_the_reader_and_the_day_to_the_query_pipeline(agent, querier):
    answer = agent("ask", question="When is the tour plan frozen?", role=DRIVER, location=BERLIN, as_of="2026-06-01")
    assert answer["answer"] == "stub"
    (request,) = querier.seen
    assert (request.reader.role, request.reader.location, request.as_of) == (DRIVER, BERLIN, dt.date(2026, 6, 1))
