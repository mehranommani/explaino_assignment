"""Real LLM through the whole ingest chain on an invented company (a few cents): governance document,
handbook, a decision by the site director, a driver interview. Needs an empty graph; wipes it afterwards."""

import re
from datetime import date

import pytest
from neo4j import GraphDatabase

from kg.config import get_settings
from kg.graph.models import Fact
from kg.graph.repository import GraphRepository, _props
from kg.graph.schema import ensure_schema
from kg.graph.vocabulary import FactStatus
from kg.ingest.parse import from_json
from kg.ingest.pipeline import Ingestor
from kg.llm.azure_openai import AzureOpenAIProvider

pytestmark = pytest.mark.e2e
TODAY = date(2026, 12, 14)

GOVERNANCE = """# 2 Governance

A company-wide rule is changed only by the Site Director, through a written decision note or an explicit statement by the Site Director, or by a new approved version of a process document. Shift Leads may propose a change, but cannot put one into force.

What a driver or a clerk describes does not change a rule, however confident the statement is.
"""
HANDBOOK = """# 4 Planning

## 4.3 Freeze

At 17:30 the tour plan is frozen. Orders that arrive after 15:00 are planned for the next day.
"""
DECISION = """Site Director: I signed decision note LOG-2026-009 yesterday. From 4 May 2026 the tour plan is frozen at 17:00, in all locations. The order cut-off stays at 15:00.
"""
DRIVER = """Interviewer: When is the tour plan frozen?

Driver: For me it is 17:30, that is how it is done here and that is the rule.
"""


def source(sid, content, **meta):
    return from_json({"id": sid, "kind": "interview_transcript", "content": content, **meta})


def document(sid, content, **meta):
    return source(sid, content, kind="process_document", status="approved", author="Pia Planer",
                  role="Process Manager", approved_by="Hanna Head (Site Director)", location="company-wide", **meta)


@pytest.fixture(scope="module")
def world():
    s = get_settings()
    driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    ensure_schema(driver)
    repo = GraphRepository(driver)
    if repo._run("MATCH (n:Entity) RETURN count(n) AS c")[0]["c"]:
        pytest.skip("the graph holds data; this test needs an empty one")
    ingestor = Ingestor(repo, AzureOpenAIProvider(s), today=lambda: TODAY)
    sources = [
        document("E2E-GOV", GOVERNANCE, date="2026-02-02", effective_from="2026-02-09"),
        document("E2E-DOC", HANDBOOK, date="2026-01-15", effective_from="2026-02-01"),
        source("E2E-HEAD", DECISION, date="2026-04-21", author="Hanna Head", role="Site Director", location="Munich"),
        source("E2E-DRV", DRIVER, date="2026-05-19", author="Dora Driver", role="Driver", location="Berlin"),
    ]
    reports = {s.source.id: ingestor.ingest(s) for s in sources}
    facts = {f.id: f for f in (Fact(**_props(r["n"])) for r in repo._run("MATCH (f:Fact) RETURN f AS n"))}
    stated = {sid: [facts[r["id"]] for r in repo._run(
        "MATCH (f:Fact)-[:STATED_IN]->(:Source {id: $s}) RETURN f.id AS id", s=sid)] for sid in reports}
    again = ingestor.ingest(sources[1])
    yield reports, facts, stated, again, repo
    repo._run("MATCH (n:Entity) DETACH DELETE n")
    repo._run("MATCH (n:Fact) DETACH DELETE n")
    repo._run("MATCH (s:Source) WHERE s.id STARTS WITH 'E2E-' DETACH DELETE s")
    driver.close()


def freezes(facts):
    return [f for f in facts if "freeze" in f.statement.lower() or "frozen" in f.statement.lower()]


def test_the_handbook_adds_the_rule_from_its_effective_date(world):  # T-DEC-04
    reports, _, stated, _, _ = world
    assert reports["E2E-DOC"].added
    f = next(f for f in freezes(stated["E2E-DOC"]) if f.value.startswith("17:30"))
    assert f.valid_from == date(2026, 2, 1) and f.kind == "rule"


def test_the_directors_decision_supersedes_from_the_named_day(world):  # T-DEC-05
    reports, _, stated, _, _ = world
    old = next(f for f in freezes(stated["E2E-DOC"]) if f.value.startswith("17:30"))
    new = next(f for f in freezes(stated["E2E-HEAD"]) if f.value.startswith("17:00") and f.kind == "rule")
    assert (old.status, old.valid_to) == (FactStatus.SUPERSEDED, date(2026, 5, 3))
    assert (new.status, new.valid_from, new.recorded_on) == (FactStatus.VALID, date(2026, 5, 4), TODAY)
    assert [(s.old_fact_id, s.new_fact_id) for s in reports["E2E-HEAD"].superseded] == [(old.id, new.id)]


def test_the_unchanged_cutoff_is_not_a_change(world):  # T-DEC-06
    reports, facts, _, _, _ = world
    cutoff = [f for f in facts.values() if "15:00" in f.value]
    assert cutoff and all(f.status == FactStatus.VALID for f in cutoff)
    assert not any("15:00" in f.value for f in facts.values() if f.status == FactStatus.SUPERSEDED)


def test_a_drivers_rule_claim_never_changes_the_valid_rule(world):  # T-DEC-07
    reports, facts, _, _, _ = world
    times = [f for f in freezes(facts.values()) if re.fullmatch(r"\d\d:\d\d", f.value) and f.kind == "rule"]
    assert [f.value for f in times if f.status == FactStatus.VALID] == ["17:00"]
    assert not reports["E2E-DRV"].superseded and not reports["E2E-DRV"].ended
    assert [f.value for f in times if f.status == FactStatus.SUPERSEDED] == ["17:30"]  # history stays


def test_the_same_source_again_changes_nothing(world):  # T-ING-18
    _, facts, _, again, repo = world
    assert again.outcome == "unchanged" and not again.added and not again.superseded
    assert len(repo._run("MATCH (f:Fact) RETURN f.id")) == len(facts)


def test_the_report_always_has_the_seven_buckets(world):  # T-ING-20
    reports, _, _, _, _ = world
    for r in reports.values():
        assert set(r.model_dump()) >= {"added", "confirmed", "superseded", "disputed", "pending", "ended", "affected", "dropped"}
