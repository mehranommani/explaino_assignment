"""Real LLM through extraction, resolution, policy and decision on an invented company (a few cents).
Decisions are applied in memory (the writer is KG-09). Needs an empty graph; wipes it afterwards."""

import re
from datetime import date

import pytest
from neo4j import GraphDatabase

from kg.config import get_settings
from kg.graph.models import Fact, Source
from kg.graph.repository import GraphRepository
from kg.graph.schema import ensure_schema
from kg.graph.vocabulary import FactStatus
from kg.ingest.chunk import chunk_source
from kg.ingest.decide import Action, decide
from kg.ingest.extract import extract_source
from kg.ingest.kinds import Kinds
from kg.ingest.policy import Policy, store_policy
from kg.ingest.resolve import Resolver
from kg.ingest.resolve_source import resolve_extraction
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


@pytest.fixture(scope="module")
def world():
    s = get_settings()
    driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    ensure_schema(driver)
    repo = GraphRepository(driver)
    if repo._run("MATCH (n:Entity) RETURN count(n) AS c")[0]["c"]:
        pytest.skip("the graph holds data; this test needs an empty one")
    llm = AzureOpenAIProvider(s)
    facts: dict[str, Fact] = {}
    policy = Policy(repo)

    def ingest(src: Source, governance=False) -> list:
        repo.upsert_source(src)
        ext = extract_source(llm, src, chunk_source(src), kinds=Kinds(repo).allowed())
        resolver = Resolver(repo, llm)
        out = resolve_extraction(resolver, src, ext)
        if governance:
            store_policy(resolver, out.claims, src, TODAY)
            return []
        decisions = []
        for rc in out.claims:
            existing = [f for f in facts.values() if f.subject_id == rc.subject_id]
            d = decide(rc, existing, policy.check, src, TODAY)
            decisions.append(d)
            for f in d.facts:
                facts[f.id] = f
            if d.confirms:
                facts[d.confirms.id] = d.confirms
            for c in d.closes:
                facts[c.fact_id] = facts[c.fact_id].model_copy(update=dict(status=c.status, valid_to=c.valid_to))
        return decisions

    ingest(Source(id="E2E-GOV", kind="process_document", status="approved", date=date(2026, 2, 2),
                  effective_from=date(2026, 2, 9), author="Pia Planer", role="Process Manager",
                  approved_by="Hanna Head (Site Director)", location="company-wide", content=GOVERNANCE), governance=True)
    got = {"doc": ingest(Source(id="E2E-DOC", kind="process_document", status="approved", date=date(2026, 1, 15),
                                effective_from=date(2026, 2, 1), author="Pia Planer", role="Process Manager",
                                approved_by="Hanna Head (Site Director)", location="company-wide", content=HANDBOOK))}
    got["head"] = ingest(Source(id="E2E-HEAD", kind="interview_transcript", date=date(2026, 4, 21), author="Hanna Head",
                                role="Site Director", location="Munich", content=DECISION))
    got["driver"] = ingest(Source(id="E2E-DRV", kind="interview_transcript", date=date(2026, 5, 19), author="Dora Driver",
                                  role="Driver", location="Berlin", content=DRIVER))
    yield got, facts
    repo._run("MATCH (n:Entity) DETACH DELETE n")
    repo._run("MATCH (s:Source) WHERE s.id STARTS WITH 'E2E-' DETACH DELETE s")
    driver.close()


def freezes(facts):
    return [f for f in facts.values() if "freeze" in f.statement.lower() or "frozen" in f.statement.lower()]


def test_the_handbook_adds_the_rule_from_its_effective_date(world):  # T-DEC-04
    decisions, facts = world
    assert any(d.action == Action.ADDED for d in decisions["doc"])
    f = next(f for f in freezes(facts) if f.value.startswith("17:30"))
    assert f.valid_from == date(2026, 2, 1) and f.kind == "rule"


def test_the_directors_decision_supersedes_from_the_named_day(world):  # T-DEC-05
    decisions, facts = world
    old = next(f for f in freezes(facts) if f.value.startswith("17:30") and f.kind == "rule")
    new = next(f for f in freezes(facts) if f.value.startswith("17:00") and f.kind == "rule")
    assert (old.status, old.valid_to) == (FactStatus.SUPERSEDED, date(2026, 5, 3))
    assert (new.status, new.valid_from, new.recorded_on) == (FactStatus.VALID, date(2026, 5, 4), TODAY)


def test_the_unchanged_cutoff_is_a_confirmation_not_a_change(world):  # T-DEC-06
    decisions, facts = world
    cutoff = [f for f in facts.values() if "15:00" in f.value]
    assert cutoff and all(f.status == FactStatus.VALID for f in cutoff)


def test_a_drivers_rule_claim_never_changes_the_valid_rule(world):  # T-DEC-07
    decisions, facts = world
    times = [f for f in freezes(facts) if re.fullmatch(r"\d\d:\d\d", f.value) and f.kind == "rule"]
    assert [f.value for f in times if f.status == FactStatus.VALID] == ["17:00"]
    driver = [d for d in decisions["driver"] if d.action != Action.CONFIRMED]
    assert driver and all(d.action in (Action.DISPUTED, Action.ADDED) for d in driver)
    assert not any(d.action == Action.SUPERSEDED for d in decisions["driver"])
