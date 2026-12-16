from datetime import date, datetime

import pytest

from kg.graph.ids import entity_id, fact_id, scope_key
from kg.graph.models import Entity, Fact, Source
from kg.graph.repository import GraphError

pytestmark = pytest.mark.integration

TODAY = date(2026, 12, 13)


def ent(kind, name, **kw):
    return Entity(id=entity_id(kind, "zz-test " + name), kind=kind, name=name, **kw)


def fact(subject: Entity, value, status="valid", kind="rule", **kw):
    fid = fact_id(subject.id, "freeze time", scope_key(None), value, kind + "-zz-test", "time")
    defaults = dict(id=fid, kind=kind, statement=f"Freeze at {value}", attribute="freeze time", value=value,
                    value_type="time", status=status, recorded_on=TODAY)
    return Fact(**{**defaults, **kw})


def test_schema_has_constraints_and_indexes(driver):
    with driver.session() as s:
        names = {r["name"] for r in s.run("SHOW INDEXES").data()}
        constraints = {r["name"] for r in s.run("SHOW CONSTRAINTS").data()}
    assert {"entity_id", "fact_id", "source_id"} <= constraints
    assert {"entity_names", "entity_embedding", "fact_status", "source_content_hash"} <= names


def test_writing_twice_leaves_one_node(repo, driver, track):
    e = ent("step", "Freeze", description="v1")
    f = fact(e, "17:30")
    s = Source(id="ZZ-TEST-1", kind="interview_transcript", content="x")
    for n in (e, f, s):
        track(n.id)
    for _ in range(2):
        repo.upsert_entity(e)
        repo.upsert_fact(f)
        repo.upsert_source(s)
    with driver.session() as sess:
        n = sess.run("MATCH (n) WHERE n.id IN $ids RETURN count(n) AS n", ids=[e.id, f.id, s.id]).single()["n"]
    assert n == 3


def test_a_second_mention_in_the_same_source_adds_its_passage_and_keeps_the_first(repo, track):
    e = ent("step", "Secondment")
    f = fact(e, "5 days")
    s = Source(id="ZZ-TEST-PASSAGES", kind="process_document", content="x")
    for n in (e, f, s):
        track(n.id)
    repo.upsert_entity(e)
    repo.upsert_fact(f)
    repo.upsert_source(s)
    rule, example = "seconded for at most 5 consecutive working days", "agree to second Sepp for 5 days"
    for passage in (rule, example, rule):
        repo.add_statement(f.id, s.id, passage, confidence=0.9, recorded_on=TODAY)
    (row,) = repo.fact_sources([f.id])
    assert row["rel"]["passage"] == rule and row["rel"]["passages"] == [rule, example]


def test_a_link_written_before_passage_lists_keeps_its_passage(repo, track):
    e = ent("step", "Old link")
    f = fact(e, "6 days")
    s = Source(id="ZZ-TEST-OLDLINK", kind="process_document", content="x")
    for n in (e, f, s):
        track(n.id)
    repo.upsert_entity(e)
    repo.upsert_fact(f)
    repo.upsert_source(s)
    repo.relate("Fact", f.id, "STATED_IN", "Source", s.id, passage="old passage")
    repo.add_statement(f.id, s.id, "new passage")
    assert repo.fact_sources([f.id])[0]["rel"]["passages"] == ["old passage", "new passage"]


def test_entity_created_fields_are_set_once_and_other_fields_update(repo, track):
    e = ent("role", "Lead", created_at=date(2026, 1, 1), created_by_source="DOC-01", aliases=["TL"])
    track(e.id)
    repo.upsert_entity(e)
    repo.upsert_entity(e.model_copy(update={"created_at": TODAY, "created_by_source": "INT-09",
                                            "aliases": ["TL", "Lead"], "changed_by_source": "INT-09"}))
    got = repo.get_entity(e.id)
    assert (got.created_at, got.created_by_source) == (date(2026, 1, 1), "DOC-01")
    assert got.aliases == ["TL", "Lead"] and got.changed_by_source == "INT-09"


def test_missing_node_reads_as_none_and_unknown_relationship_is_refused(repo, track):
    assert repo.get_fact("fact:does-not-exist") is None
    e = ent("step", "A")
    track(e.id)
    repo.upsert_entity(e)
    with pytest.raises(GraphError):
        repo.relate("Entity", e.id, "REPLACES", "Entity", e.id)
    with pytest.raises(GraphError):
        repo.relate("Entity", e.id, "PART_OF", "Entity", "ent:process:missing")


def test_transaction_rolls_back_on_error(repo, track):
    e = ent("step", "Rollback")
    track(e.id)
    with pytest.raises(RuntimeError), repo.transaction() as tx:
        tx.upsert_entity(e)
        raise RuntimeError("boom")
    assert repo.get_entity(e.id) is None
    with repo.transaction() as tx:
        tx.upsert_entity(e)
    assert repo.get_entity(e.id) is not None


@pytest.fixture
def example(repo, track):
    """The LOG-2026-009 example."""
    freeze = ent("step", "Tour plan freeze", description="Planning freeze before loading",
                 aliases=["freeze"], created_at=date(2026, 2, 1), created_by_source="DOC-01",
                 changed_at=TODAY, changed_by_source="INT-02", embedding=[0.1] * 384)
    process = ent("process", "Route planning")
    owner = ent("role", "Process Manager")
    loc = ent("location", "Hamburg")
    log = ent("decision_note", "LOG-2026-009")
    group = ent("group", "Process Office")
    llist = ent("document", "Loading list")
    f1 = fact(freeze, "17:30", status="superseded", valid_from=date(2026, 2, 1), valid_to=date(2026, 5, 3),
              valid_from_precision="day", stated_by_person="Hans", stated_by_role="Head of Logistics",
              authority="Head of Logistics may change company-wide rules (G1)", authority_rule="G1",
              confidence=0.9, visible_to=["all employees"])
    f2 = fact(freeze, "17:00", valid_from=date(2026, 5, 4), approval_ref="LOG-2026-009",
              approval_state="approved", approval_required_from="Head of Logistics")
    f3 = fact(llist, "at the freeze")
    f4 = fact(freeze, "17:45", status="valid", kind="practice", scope="Hamburg")
    f5 = fact(freeze, "16:00", status="disputed")
    f6 = fact(freeze, "18:00", status="proposed", approval_state="pending")
    d1 = Source(id="ZZ-TEST-DOC-01", kind="process_document", title="Process doc", date=date(2026, 2, 1),
                version="3.1", status="approved", approved_by="Head of Logistics", effective_from=date(2026, 2, 1),
                replaces="ZZ-TEST-DOC-00", visible_to=["all employees"], content="Freeze 17:30",
                content_hash="h1", ingested_on=datetime(2026, 12, 13, 10, 0))
    d0 = Source(id="ZZ-TEST-DOC-00", kind="process_document")
    i2 = Source(id="ZZ-TEST-INT-02", kind="interview_transcript", author="Ana", role="Dispatcher",
                location="Munich", visible_to=["Process Manager"], content_hash="h2",
                dropped=[{"statement": "a story", "type": "anecdote", "reason": "not a rule"}])
    nodes = [freeze, process, owner, loc, log, group, llist]
    facts = [f1, f2, f3, f4, f5, f6]
    sources = [d1, d0, i2]
    for n in [*nodes, *facts, *sources]:
        track(n.id)
    for n in nodes:
        repo.upsert_entity(n)
    for n in facts:
        repo.upsert_fact(n)
    for n in sources:
        repo.upsert_source(n)
    repo.relate("Entity", freeze.id, "PART_OF", "Entity", process.id, order=3)
    repo.relate("Entity", freeze.id, "OWNED_BY", "Entity", owner.id)
    repo.relate("Entity", freeze.id, "APPLIES_AT", "Entity", loc.id)
    repo.relate("Entity", owner.id, "MEMBER_OF", "Entity", group.id, source_id="DOC-02")
    for f, e in ((f1, freeze), (f2, freeze), (f3, llist), (f4, freeze)):
        repo.relate("Fact", f.id, "ABOUT", "Entity", e.id)
    repo.relate("Fact", f1.id, "STATED_IN", "Source", d1.id, passage="Freeze at 17:30", stated_by_person="Hans",
                stated_by_role="Head of Logistics", confidence=0.9, recorded_on=TODAY)
    repo.relate("Fact", f2.id, "REPLACES", "Fact", f1.id, valid_from=date(2026, 5, 4))
    repo.relate("Fact", f2.id, "BASED_ON", "Entity", log.id)
    repo.relate("Fact", f3.id, "DEPENDS_ON", "Fact", f2.id)
    repo.relate("Fact", f4.id, "DEVIATES_FROM", "Fact", f1.id)
    repo.relate("Fact", f5.id, "CONFLICTS_WITH", "Fact", f2.id, reason="Not authorised (G4)")
    repo.relate("Fact", f4.id, "APPLIES_AT", "Entity", loc.id)
    repo.relate("Fact", f4.id, "EXCEPTION_TO", "Fact", f2.id)
    repo.relate("Fact", f4.id, "APPLIES_TO", "Entity", llist.id)
    repo.relate("Source", d1.id, "REPLACES", "Source", d0.id)
    repo.relate("Source", i2.id, "VISIBLE_TO", "Entity", owner.id)
    return dict(freeze=freeze, process=process, owner=owner, loc=loc, log=log, llist=llist,
                f1=f1, f2=f2, f3=f3, f4=f4, f5=f5, f6=f6, d1=d1, i2=i2)


def test_entity_labels_read_back(repo, example):
    e = repo.read("Entity", example["freeze"].id)
    assert e["node"] == example["freeze"]
    out = {(r["type"], r["id"]): r for r in e["out"]}
    assert out[("PART_OF", example["process"].id)]["rel"] == {"order": 3}
    assert ("OWNED_BY", example["owner"].id) in out and ("APPLIES_AT", example["loc"].id) in out
    assert repo.read("Entity", example["owner"].id)["out"][0]["type"] == "MEMBER_OF"


def test_fact_labels_read_back(repo, example):
    f1 = repo.read("Fact", example["f1"].id)
    assert f1["node"] == example["f1"]
    assert (f1["node"].authority_rule, f1["node"].confidence, f1["node"].status) == ("G1", 0.9, "superseded")
    stated = [r for r in f1["out"] if r["type"] == "STATED_IN"][0]
    assert stated["id"] == example["d1"].id and stated["rel"]["passage"] == "Freeze at 17:30"
    assert stated["rel"]["recorded_on"] == TODAY
    assert repo.get_fact(example["f2"].id).approval_ref == "LOG-2026-009"
    assert repo.get_fact(example["f5"].id).status == "disputed"
    assert repo.get_fact(example["f6"].id).approval_state == "pending"
    assert repo.get_fact(example["f4"].id).kind == "practice"
    conflict = repo.traverse("Fact", example["f5"].id, "CONFLICTS_WITH")[0]
    assert conflict["id"] == example["f2"].id and conflict["rel"]["reason"].startswith("Not authorised")
    based = repo.traverse("Fact", example["f2"].id, "BASED_ON")[0]
    assert based["id"] == example["log"].id
    scope = {r["type"] for r in repo.read("Fact", example["f4"].id)["out"]}
    assert {"APPLIES_AT", "APPLIES_TO", "EXCEPTION_TO", "DEVIATES_FROM"} <= scope


def test_source_labels_read_back(repo, example):
    d1 = repo.get_source(example["d1"].id)
    assert d1 == example["d1"] and d1.ingested_on == datetime(2026, 12, 13, 10, 0)
    i2 = repo.get_source(example["i2"].id)
    assert i2.dropped[0]["type"] == "anecdote" and i2.location == "Munich"
    assert repo.traverse("Source", d1.id, "REPLACES")[0]["id"] == "ZZ-TEST-DOC-00"
    assert repo.traverse("Source", i2.id, "VISIBLE_TO")[0]["id"] == example["owner"].id


def test_replaced_by_and_affects_by_reverse_traversal(repo, example):
    replaced_by = repo.traverse("Fact", example["f1"].id, "REPLACES", direction="in")
    assert [n["id"] for n in replaced_by] == [example["f2"].id]
    assert replaced_by[0]["rel"]["valid_from"] == date(2026, 5, 4)
    affects = repo.traverse("Fact", example["f2"].id, "DEPENDS_ON", direction="in")
    assert [n["id"] for n in affects] == [example["f3"].id]
    assert [e["id"] for e in repo.read("Fact", example["f2"].id)["in"] if e["type"] == "DEPENDS_ON"] == [example["f3"].id]
