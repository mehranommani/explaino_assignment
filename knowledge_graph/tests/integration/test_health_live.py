import pytest
from fastapi.testclient import TestClient

from kg.api import app

pytestmark = pytest.mark.integration


def test_health_with_real_neo4j():
    with TestClient(app) as client:  # runs lifespan, needs .env + Neo4j
        assert client.get("/health").json() == {"status": "ok", "neo4j": "ok"}
