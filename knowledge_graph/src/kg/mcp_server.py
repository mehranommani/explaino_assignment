"""Reader-aware MCP server over stdio (ADR 0002). An agent walks the graph as one reader; every tool needs the
reader's role (and location) and answers from `Exporter` and `Querier`, which sit behind the same permission
filter as the HTTP API. There is no tool that takes Cypher."""

import datetime as dt
import logging
import sys
from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from kg.export.schemas import EntityListing, FactListing, History, Walk
from kg.export.service import Exporter, NotAllowed, NotFound
from kg.graph.vocabulary import FactStatus
from kg.llm.base import LLMError
from kg.query.schemas import QueryRequest, QueryResponse, ReaderIn
from kg.query.service import Querier

INSTRUCTIONS = (
    "Questions about how work runs at Kranich Fracht GmbH. Every tool needs the role (and location) of the person "
    "you act for: you see exactly what that person may see, nothing more. Start with find_entities, then "
    "get_facts for an entity, traverse to follow links (DEPENDS_ON in = what depends on it), get_history for the "
    "line of values a fact belongs to, or ask for a worded answer."
)


def _reader_view(call, *args, **kwargs):
    try:
        return call(*args, **kwargs)
    except (NotAllowed, NotFound) as err:
        raise ToolError(str(err)) from None


def build_server(exporter: Exporter, querier: Querier) -> FastMCP:
    server = FastMCP("kranich-knowledge-graph", instructions=INSTRUCTIONS)

    @server.tool()
    def find_entities(name: str, role: str, location: str | None = None) -> EntityListing:
        """Entities whose name or alias contains `name`, exact matches first. `role` and `location` are the reader."""
        return _reader_view(exporter.entities, role, location, name=name)

    @server.tool()
    def get_entity(entity_id: str, role: str, location: str | None = None) -> EntityListing:
        """One entity by its id (an id from find_entities). `role` and `location` are the reader."""
        return _reader_view(exporter.entities, role, location, entity_id=entity_id)

    @server.tool()
    def get_facts(entity_id: str, role: str, location: str | None = None, as_of: dt.date | None = None,
                  status: FactStatus | None = None, kind: Literal["rule", "practice"] | None = None) -> FactListing:
        """The facts about an entity (id, name or alias) the reader may see, with status, validity and sources.
        `as_of` keeps the facts in force on that day; `kind` separates rules from how work really runs."""
        return _reader_view(exporter.facts, role, location, entity_id, status, kind, as_of)

    @server.tool()
    def traverse(from_id: str, relationship: str, role: str, location: str | None = None,
                 direction: Literal["out", "in", "both"] = "out") -> Walk:
        """Neighbours of an entity or fact over one relationship type, among what the reader may see. Types:
        ABOUT, APPLIES_AT, APPLIES_TO, BASED_ON, DEPENDS_ON, STATED_IN, REPLACES, EXCEPTION_TO, CONFLICTS_WITH,
        DEVIATES_FROM, PART_OF, OWNED_BY, HAS_ROLE, MEMBER_OF. direction "in" reads the edge backwards."""
        return _reader_view(exporter.traverse, role, location, from_id, relationship, direction)

    @server.tool()
    def get_history(fact_id: str, role: str, location: str | None = None) -> History:
        """What a fact replaced and what replaced it, oldest first, and the facts it conflicts with or is an
        exception to. Only facts the reader may see."""
        return _reader_view(exporter.history, role, location, fact_id)

    @server.tool()
    def ask(question: str, role: str, location: str | None = None, as_of: dt.date | None = None) -> QueryResponse:
        """A worded answer with its facts, sources and open points, as POST /query gives it."""
        try:
            return querier.ask(QueryRequest(question=question, as_of=as_of, reader=ReaderIn(role=role, location=location)))
        except LLMError as err:
            raise ToolError(f"the language model could not process the question: {err}") from None

    return server


def main() -> None:
    from neo4j import GraphDatabase

    from kg.api import default_ingestor, querier_of
    from kg.config import get_settings

    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)  # stdout carries the protocol
    s = get_settings()
    driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    ingestor = default_ingestor(driver)
    try:
        build_server(Exporter(ingestor.repo, []), querier_of(ingestor)).run()
    finally:
        driver.close()


if __name__ == "__main__":
    main()
