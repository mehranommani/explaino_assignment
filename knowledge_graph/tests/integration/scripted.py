"""Scripted ingestion for integration tests: the extraction is given and everything after it is real
(name matching, decisions, writing, Neo4j). Roles, steps and rules are made up. `run` skips when the graph holds
real governance for "company-wide rule"."""

from datetime import date

import pytest

from kg.ingest import pipeline as pipeline_module
from kg.ingest import resolve as resolve_module
from kg.ingest.parse import from_json
from kg.ingest.pipeline import Ingestor
from kg.ingest.schemas import ExtractionResult, Relation
from kg.llm.fake import FakeProvider
from tests.helpers import gated

TODAY = date(2026, 12, 14)
CLASS_ID = "ent:rule_class:company-wide-rule"
ALL = "ent:group:all-employees"
REF = "LOG-9999-901"
REF_ID = "ent:decision_note:log-9999-901"
CR_REF = "CR-9999-902"
CR_REF_ID = "ent:change_request:cr-9999-902"
P = "ZZ Test "
CHIEF = P + "Chief"


@pytest.fixture
def run(repo, driver, monkeypatch):
    """ingest(source id, claims, relations=...) -> report, with the extraction scripted."""
    existed = {i: repo._run("MATCH (n {id: $id}) RETURN count(n) AS c", id=i)[0]["c"] > 0 for i in (CLASS_ID, ALL)}
    if existed[CLASS_ID] and repo._run("MATCH (:Fact)-[:ABOUT]->(:Entity {id: $id}) RETURN 1 LIMIT 1", id=CLASS_ID):
        pytest.skip("the graph holds real governance; this test needs a clean one")
    monkeypatch.setattr(resolve_module, "judge_entities", lambda llm, cases: [None] * len(cases))
    monkeypatch.setattr(resolve_module, "judge_attributes", lambda llm, cases: [None] * len(cases))
    monkeypatch.setattr(pipeline_module, "mark_overlap", lambda llm, claims, facts_about: None)  # every other value conflicts
    monkeypatch.setattr(pipeline_module, "link_changes", lambda llm, claims, repo, embed_fn, source_id, stated=None: claims)
    plan: dict[str, ExtractionResult] = {}
    ingestor = Ingestor(repo, FakeProvider(), today=lambda: TODAY, extract=lambda parsed: plan[parsed.source.id])

    def ingest(sid, claims, relations=(), kind="interview_transcript", dropped=(), **meta):
        plan[sid] = ExtractionResult(claims=list(claims), relations=list(relations), dropped=list(dropped))
        return ingestor.ingest(from_json({"id": sid, "kind": kind, "content": f"text of {sid}", **meta}))

    yield ingest
    with driver.session() as s:
        s.run("MATCH (f:Fact)-[:STATED_IN]->(x:Source) WHERE x.id STARTS WITH 'ZZ-TEST' DETACH DELETE f").consume()
        s.run("MATCH (n) WHERE toLower(n.id) CONTAINS 'zz-test' OR n.id IN $refs DETACH DELETE n",
              refs=[REF_ID, CR_REF_ID]).consume()
        for entity_id, was_there in existed.items():
            if not was_there:
                s.run("MATCH (n {id: $id}) DETACH DELETE n", id=entity_id).consume()


GOVERNANCE = gated(subject_name="company-wide rule", subject_kind="rule_class", rule_class="governance policy",
                   attribute="may be changed by", value=CHIEF, principle="A1",
                   statement="Only the Chief changes company-wide rules", passage="Only the Chief changes")


def freeze(value, **kw):
    return gated(subject_name=P + "Tour freeze", subject_kind="step", attribute="freeze time", value=value,
                 statement=f"The tour plan is frozen at {value}", **kw)


LIST_TIMING = gated(subject_name=P + "Loading list", subject_kind="step", attribute="release time", value="at the freeze",
                    value_type="text", statement="The loading list goes out at the freeze",
                    depends_on=[P + "Tour freeze: freeze time"])


def part_of(step, order):
    return Relation(from_name=P + step, from_kind="step", relation="PART_OF", to_name=P + "Route planning",
                    to_kind="process", order=order, passage="p", chunk=0)


OWNED = Relation(from_name=P + "Tour freeze", from_kind="step", relation="OWNED_BY", to_name=CHIEF, to_kind="role",
                 order=None, passage="p", chunk=0)
HEAD = dict(author=P + "Hanna", role=CHIEF, location=P + "Munich")


def start(run):
    run("ZZ-TEST-GOV", [GOVERNANCE], kind="process_document", status="approved", date="2026-02-02",
        author=P + "Pia", role=P + "Planner", approved_by=f"{P}Hanna ({CHIEF})", location="company-wide")
    return run("ZZ-TEST-DOC", [freeze("17:30"), LIST_TIMING],
               [part_of("Check", 2), part_of("Tour freeze", 3), OWNED], kind="process_document", status="approved",
               date="2026-03-01", effective_from="2026-03-01", author=P + "Pia", role=P + "Planner",
               approved_by=f"{P}Hanna ({CHIEF})", location="company-wide")
