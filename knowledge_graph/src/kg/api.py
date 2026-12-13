"""HTTP API. Endpoints are added task by task."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from neo4j import GraphDatabase

from kg.config import get_settings
from kg.graph.schema import ensure_schema


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    app.state.driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    ensure_schema(app.state.driver)
    yield
    app.state.driver.close()


app = FastAPI(title="Kranich knowledge graph", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    try:
        app.state.driver.verify_connectivity()
    except Exception:
        return {"status": "degraded", "neo4j": "unreachable"}
    return {"status": "ok", "neo4j": "ok"}
