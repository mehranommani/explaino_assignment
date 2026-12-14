import pytest
from neo4j import GraphDatabase

from kg.config import get_settings
from kg.graph.repository import GraphRepository
from kg.graph.schema import ensure_schema
from tests.integration.query_world import world  # noqa: F401
from tests.integration.scripted import run  # noqa: F401


@pytest.fixture(scope="session")
def driver():
    s = get_settings()
    d = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    ensure_schema(d)
    yield d
    d.close()


@pytest.fixture
def repo(driver):
    return GraphRepository(driver)


@pytest.fixture
def track(driver):
    """Register ids a test creates; they are removed afterwards so real data is never touched."""
    ids: list[str] = []
    yield ids.append
    with driver.session() as s:
        s.run("MATCH (n) WHERE n.id IN $ids DETACH DELETE n", ids=ids).consume()
