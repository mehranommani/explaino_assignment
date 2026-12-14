"""The six real sources (data/, never published) loaded through the API with the real model, plus the unseen
sources of tests/fixtures/unseen. It needs an empty graph. It writes the whole company and removes it again; if
the graph already holds data, the test is skipped and nothing is touched."""

import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kg.api import create_app

ROOT = Path(__file__).parents[3]
DATA = ROOT / "data"
SCRIPTS = ROOT / "knowledge_graph" / "scripts"
UNSEEN = Path(__file__).parents[1] / "fixtures" / "unseen"
sys.path.insert(0, str(SCRIPTS))
HEAD = "Head of Logistics"

from load_sources import sources_in  # noqa: E402


def graph_size(driver) -> int:
    with driver.session() as s:
        return s.run("MATCH (n) RETURN count(n) AS c").single()["c"]


def wipe(driver) -> None:
    with driver.session() as s:
        s.run("MATCH (n) DETACH DELETE n").consume()


def ingest_file(client: TestClient, path: Path, **meta) -> dict:
    """A rate-limited model gives a 502; what was read is cached, so the retry only continues (as scripts/load_sources.py)."""
    for attempt in range(5):
        r = client.post("/ingest", files={"file": (path.name, path.read_bytes())}, data=meta)
        if r.status_code != 502:
            break
        time.sleep(60)
    assert r.status_code == 200, f"{path.name}: {r.status_code} {r.text[:300]}"
    return r.json()


def load_six(client: TestClient) -> dict[str, dict]:
    """source id -> its ingest report, oldest source first."""
    return {sid: ingest_file(client, path) for sid, path in sources_in(DATA)}


def empty_graph_or_skip(driver) -> None:
    if not DATA.exists() or not any(DATA.glob("DOC-01*.pdf")):
        pytest.skip("the six source files are not in data/ (they are not published)")
    if graph_size(driver):
        pytest.skip("this test writes the whole company and needs an empty graph (docker compose down -v)")


def start(driver) -> TestClient:
    empty_graph_or_skip(driver)
    return TestClient(create_app())


def export(client: TestClient, role: str = HEAD, location: str | None = None) -> dict:
    r = client.get("/graph/export", params={"role": role, **({"location": location} if location else {})})
    assert r.status_code == 200, r.text
    return r.json()


def facts_with(client: TestClient, *words: str, role: str = HEAD, data: dict | None = None, **where) -> list[dict]:
    """Facts of the export whose statement holds every word and whose fields equal `where`."""
    found = []
    for f in (data or export(client, role))["facts"]:
        text = f["statement"].lower()
        if all(w.lower() in text for w in words) and all(f.get(k) == v for k, v in where.items()):
            found.append(f)
    return found


def ask(client: TestClient, question: str, role: str, location: str | None = None, as_of: str | None = None) -> dict:
    body = {"question": question, "reader": {"role": role, **({"location": location} if location else {})}}
    if as_of:
        body["as_of"] = as_of
    r = client.post("/query", json=body)
    assert r.status_code == 200, r.text
    return r.json()
