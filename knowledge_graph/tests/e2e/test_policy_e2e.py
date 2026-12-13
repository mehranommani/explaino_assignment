"""Real LLM: governance text of an invented company becomes policy facts and the check follows them.
The roles are made up, so nothing in the code can know them. Needs an empty graph; wipes it afterwards."""

from datetime import date

import pytest
from neo4j import GraphDatabase

from kg.config import get_settings
from kg.graph.models import Source
from kg.graph.repository import GraphRepository
from kg.graph.schema import ensure_schema
from kg.ingest.chunk import chunk_source
from kg.ingest.extract import extract_source
from kg.ingest.kinds import Kinds
from kg.ingest.policy import Policy, store_policy
from kg.ingest.resolve import Resolver
from kg.ingest.resolve_source import resolve_extraction
from kg.llm.azure_openai import AzureOpenAIProvider

pytestmark = pytest.mark.e2e

TEXT = """# 2 Governance

A company-wide rule is changed only by the Site Director, through a written decision note or through an explicit statement by the Site Director. Shift Leads and the Quality Desk may propose a change, but none of them can put one into force.

A location exception is proposed by the Shift Lead of that location. It is valid only once the Site Director has approved it by decision note.

The Dock Supervisor owns the internal routines of the own dock and may change them without asking anybody.

What a driver or a clerk describes does not change a rule, however confident the statement is.
"""
HERE = "ent:location:e2e-here"


@pytest.fixture(scope="module")
def world():
    s = get_settings()
    driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    ensure_schema(driver)
    repo = GraphRepository(driver)
    if repo._run("MATCH (n:Entity) RETURN count(n) AS c")[0]["c"]:
        pytest.skip("the graph holds data; this test needs an empty one")
    llm = AzureOpenAIProvider(s)
    src = Source(id="E2E-GOV", kind="process_document", status="approved", date=date(2026, 2, 2),
                 effective_from=date(2026, 2, 9), author="Pia Planer", role="Process Manager",
                 location="company-wide", visible_to=["all employees"], content=TEXT)
    repo.upsert_source(src)
    ext = extract_source(llm, src, chunk_source(src), kinds=Kinds(repo).allowed())
    resolver = Resolver(repo, llm)
    out = resolve_extraction(resolver, src, ext)
    store_policy(resolver, out.claims, src, date(2026, 12, 14))
    yield Policy(repo), repo
    repo._run("MATCH (f:Fact) DETACH DELETE f")
    repo._run("MATCH (n:Entity) DETACH DELETE n")
    repo._run("MATCH (s:Source {id: 'E2E-GOV'}) DETACH DELETE s")
    driver.close()


def verdict(world, role, cls, change, **kw):
    policy, repo = world
    entity = repo.find_entities_by_key(role)[0]
    return policy.check(entity.id, cls, change, date(2026, 6, 1), **kw)


def test_the_policy_is_read_from_the_text(world):  # T-POL-14
    assert verdict(world, "site-director", "company-wide rule", "changes", via="explicit statement").result == "allowed"
    assert verdict(world, "site-director", "company-wide rule", "changes", via="decision note").result == "allowed"
    assert verdict(world, "shift-lead", "company-wide rule", "changes").result == "not_allowed"
    assert verdict(world, "quality-desk", "company-wide rule", "changes").result == "not_allowed"


def test_an_exception_is_proposed_locally_and_approved_by_the_director(world):
    v = verdict(world, "shift-lead", "location exception", "changes", claim_location_id=HERE, speaker_location_id=HERE)
    assert v.result == "needs_approval" and "Site Director" in v.approver
    assert verdict(world, "site-director", "location exception", "approves").result == "allowed"


def test_internal_routines_and_descriptions(world):
    assert verdict(world, "dock-supervisor", "internal warehouse procedure", "changes",
                   claim_location_id=HERE, speaker_location_id=HERE).result == "allowed"
    assert verdict(world, "shift-lead", "described practice", "changes").result == "not_allowed"
