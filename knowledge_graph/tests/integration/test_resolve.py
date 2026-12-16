from datetime import date

import pytest

from kg.graph.models import Entity, Fact, Source
from kg.ingest import resolve as resolve_module
from kg.ingest.extract import ExtractionResult
from kg.ingest.judge import JudgeAnswer, Verdict
from kg.ingest.names import name_key
from kg.ingest.audience import resolve_audience
from kg.ingest.people import register_source_people
from kg.ingest.resolve import Mention, Resolver
from kg.ingest.resolve_source import resolve_extraction
from kg.ingest.schemas import ExtractedEntity, Relation
from kg.llm.fake import FakeProvider
from kg.permissions import resolve_reader
from tests.helpers import gated

pytestmark = pytest.mark.integration
ALL = "ent:group:all-employees"


@pytest.fixture
def judged(monkeypatch):
    """Replace the LLM judge by a rule; records what it was asked."""
    calls: list[list[str]] = []
    rule = {"fn": lambda case: None}

    def fake(llm, cases):
        calls.append([c.name for c in cases])
        answers = [rule["fn"](c) for c in cases]  # an id means "same"
        return [JudgeAnswer(a, Verdict.SAME) if isinstance(a, str) else a for a in answers]

    monkeypatch.setattr(resolve_module, "judge_entities", fake)
    return calls, rule


@pytest.fixture
def cleanup(driver):
    existed = {}
    with driver.session() as s:
        existed["all"] = s.run("MATCH (n {id: $id}) RETURN count(n) AS c", id=ALL).single()["c"] > 0
    yield
    with driver.session() as s:
        s.run("MATCH (n) WHERE n.id CONTAINS 'zz-test' OR n.id CONTAINS 'zztest' DETACH DELETE n").consume()
        if not existed["all"]:
            s.run("MATCH (n {id: $id}) DETACH DELETE n", id=ALL).consume()


@pytest.fixture
def make(repo, cleanup, judged):
    def build() -> Resolver:
        return Resolver(repo, FakeProvider(), today=lambda: date(2026, 12, 13))
    return build


SRC = Source(id="ZZ-TEST-S", kind="interview_transcript", author="ZZ Test Felix", role="ZZ Test Dispatcher (ZZ Test Office)",
             location="ZZ Test Munich", date=date(2026, 3, 10), extra={"interviewer": "ZZ Test Erika (ZZ Test Process Manager)"})


def test_exact_match_by_name_alias_and_spelling_needs_no_llm(make, repo, judged):
    r = make()
    first = r.one(Mention("ZZ Test Tour plan freeze", "step", aliases=("ZZ Test freeze",)), SRC)
    for spelling in ("zz test freeze", "ZZ  Test Tour-plan freeze", "ZZ Test Tour plan freeze"):
        assert make().one(Mention(spelling, "process"), SRC).id == first.id  # step vs process may be the same thing
    assert judged[0] == []


def test_a_specific_case_of_a_category_gets_its_own_entity_linked_by_instance_of(make, repo, judged):
    _, rule = judged
    category = make().one(Mention("ZZ Test location exception", "rule_class",
                                  description="An approved deviation from a company-wide rule at one location"), SRC)
    rule["fn"] = lambda case: JudgeAnswer(category.id, Verdict.INSTANCE_OF)
    case = make().one(Mention("ZZ Test Exception X-1 pharma", "thing"), SRC)
    assert case.id != category.id
    assert [n["id"] for n in repo.traverse("Entity", case.id, "INSTANCE_OF")] == [category.id]
    stored = repo.get_entity(category.id)
    assert "ZZ Test Exception X-1 pharma" not in stored.aliases  # the category is not renamed or merged


def test_new_name_for_a_known_thing_is_added_as_alias_and_marked_changed(make, repo, judged):
    calls, rule = judged
    bridge = make().one(Mention("ZZ Test Koehlbrand bridge", "location", description="Bridge over the Elbe at the port"),
                        SRC)
    rule["fn"] = lambda case: case.candidates[0].id if "bridge" in case.name else None
    got = make().one(Mention("ZZ Test that big bridge at the port", "location"),
                     Source(id="ZZ-TEST-INT4", kind="interview_transcript"))
    assert got.id == bridge.id and "ZZ Test that big bridge at the port" in got.aliases
    stored = repo.get_entity(bridge.id)
    assert stored.changed_by_source == "ZZ-TEST-INT4" and stored.created_by_source == "ZZ-TEST-S"
    assert "ZZ Test that big bridge at the port" in stored.aliases and len(stored.embedding) == 384
    assert make().one(Mention("ZZ Test that big bridge at the port", "location"), SRC).id == bridge.id  # now exact
    assert len(calls) == 1


def test_judge_says_no_creates_a_new_entity(make, judged):
    calls, rule = judged
    a = make().one(Mention("ZZ Test order cut-off", "rule"), SRC)
    b = make().one(Mention("ZZ Test freight cut-off", "rule"), SRC)  # similar words, different thing
    assert a.id != b.id and calls  # the judge was asked and said no


def test_nothing_similar_creates_without_asking_the_judge(make, judged):
    make().one(Mention("ZZ Test Qwxzvkp", "system"), SRC)
    assert judged[0] == []


def test_first_name_in_a_source_resolves_to_the_person_at_that_site(make, repo, judged):
    r = make()
    munich = r.one(Mention("ZZ Test Munich", "location"), SRC)
    lead = r.one(Mention("ZZTestTomasz Wieczorek", "person"), SRC)
    role = r.one(Mention("ZZ Test Dispatch Team Lead", "role"), SRC)
    repo.relate("Entity", lead.id, "APPLIES_AT", "Entity", munich.id)
    repo.relate("Entity", lead.id, "HAS_ROLE", "Entity", role.id)
    got = make().one(Mention("ZZTestTomasz", "person"), SRC)
    assert got.id == lead.id and judged[0] == []
    assert repo.traverse("Entity", got.id, "HAS_ROLE")[0]["id"] == role.id
    stored = repo.get_entity(lead.id)
    assert stored.name == "ZZTestTomasz Wieczorek"
    other = Source(id="ZZ-TEST-O", kind="interview_transcript", location="ZZ Test Hamburg")
    assert make().one(Mention("ZZTestTomasz", "person"), other).id != lead.id  # not at that site: no auto-match


def test_full_name_replaces_a_first_name_only_entity(make, repo, judged):
    judged[1]["fn"] = lambda case: case.candidates[0].id if case.kind == "person" else None
    first = make().one(Mention("ZZTestMareike", "person"), SRC)
    full = make().one(Mention("ZZTestMareike Tonnies", "person"), SRC)
    assert full.id == first.id
    stored = repo.get_entity(first.id)
    assert stored.name == "ZZTestMareike Tonnies" and stored.aliases == []  # a bare first name is never an alias


def test_metadata_people_roles_departments_and_all_employees(make, repo):
    r = make()
    people = register_source_people(r, SRC)
    assert people.author.name == "ZZ Test Felix" and people.role.name == "ZZ Test Dispatcher"
    assert repo.traverse("Entity", people.author.id, "HAS_ROLE")[0]["rel"] == {"source_id": "ZZ-TEST-S", "since": date(2026, 3, 10)}
    assert repo.traverse("Entity", people.author.id, "APPLIES_AT")[0]["id"] == people.location.id
    groups = {n["id"]: repo.get_entity(n["id"]).name for n in repo.traverse("Entity", people.role.id, "MEMBER_OF")}
    assert sorted(groups.values()) == ["ZZ Test Office", "all employees"]
    assert repo.find_entities_by_key("zz-test-office")[0].kind == "group"
    assert repo.find_entities_by_key("zz-test-erika")[0].kind == "person"  # interviewer


def _source(visible_to, **kw):
    return SRC.model_copy(update={"visible_to": visible_to, **kw})


def _count(repo, key):
    return len(repo.find_entities_by_key(key))


def test_visible_to_uses_the_reader_lookup_a_role_before_an_empty_group_of_the_same_name(make, repo):
    r = make()
    driver = r.one(Mention("ZZ Test Truck Driver", "role", aliases=("ZZ Test Drivers",)), SRC)
    r.one(Mention("ZZ Test Drivers", "group"), SRC)  # an empty group, as an old load left it
    out = resolve_audience(r, _source(["ZZ Test Drivers"]))
    assert [e.id for e in out.entities] == [driver.id]
    assert out.report.entries[0].matched_by == "alias" and "ZZ Test Truck Driver" in out.report.readable_by
    assert resolve_reader(repo, "ZZ Test Drivers").role_id == driver.id  # the reader lands on the same role


def test_an_unknown_audience_creates_nothing_and_the_report_says_nobody_can_read(make, repo):
    before = _count(repo, "zz-test-everyone")
    out = resolve_audience(make(), _source(["ZZ Test everyone"]))
    assert out.entities == [] and _count(repo, "zz-test-everyone") == before == 0
    assert out.report.entries[0].matched_by == "unresolved" and out.report.readable_by == []
    assert any("gives nobody access" in w for w in out.warnings)
    assert any(w.startswith("nobody can read this source") for w in out.warnings)


def test_two_roles_with_the_same_alias_give_no_access(make, repo):
    r = make()
    for name in ("ZZ Test Night Planner", "ZZ Test Day Planner"):  # as two sources could have named them
        repo.upsert_entity(Entity(id=f"ent:role:{name_key(name)}", kind="role", name=name, aliases=["ZZ Test Planner X"]))
    out = resolve_audience(r, _source(["ZZ Test Planner X"]))
    assert out.entities == [] and out.report.entries[0].matched_by == "ambiguous"


def test_all_employees_reaches_every_role_and_a_group_reaches_its_members(make, repo):
    r = make()
    register_source_people(r, SRC)  # "ZZ Test Dispatcher (ZZ Test Office)": a role in a department
    out = resolve_audience(r, _source(["all employees", "ZZ Test Office"]))
    assert {e.id for e in out.entities} >= {ALL}
    assert "ZZ Test Dispatcher" in out.report.readable_by and not out.warnings


def test_membership_is_read_from_approved_documents_not_from_interviews(make, repo):
    said = Relation(from_name="ZZ Test Yard Clerk", from_kind="role", relation="MEMBER_OF",
                    to_name="ZZ Test Process Board", to_kind="group", order=None, passage="p", chunk=0)
    heard = resolve_extraction(make(), SRC, ExtractionResult(claims=[], entities=[], relations=[said]))
    assert heard.relations_written == 0 and heard.dropped[0].type == "relation"
    assert _count(repo, "zz-test-process-board") == 0  # not even the names are created
    doc = SRC.model_copy(update={"id": "ZZ-TEST-DOC", "kind": "document", "status": "approved"})
    written = resolve_extraction(make(), doc, ExtractionResult(claims=[], entities=[], relations=[said]))
    clerk = repo.find_entities_by_key("zz-test-yard-clerk")[0]
    assert written.dropped == [] and "ent:group:zz-test-process-board" in repo.group_ids_of(clerk.id)


def test_attributes_reuse_the_spelling_already_on_the_subject(make, repo, cleanup):
    r = make()
    subject = r.one(Mention("ZZ Test Plan freeze", "step"), SRC)
    repo.upsert_fact(Fact(id="fact:zz-test-1", kind="rule", statement="s", attribute="freeze time", value="17:30",
                          status="valid", recorded_on=date(2026, 1, 1)))
    repo.relate("Fact", "fact:zz-test-1", "ABOUT", "Entity", subject.id)
    sid = subject.id
    r.llm = FakeProvider(json_reply=lambda t, m, s: {"decisions": [{"item": 0, "match": None}]})
    out = r.resolve_attributes([(sid, "Plan freeze", "freeze_time"), (sid, "Plan freeze", "time of freeze"),
                                (sid, "Plan freeze", "Freeze Time"), (sid, "Plan freeze", "freeze duration")])
    assert out == {(sid, "freeze_time"): "freeze time", (sid, "time of freeze"): "freeze time",
                   (sid, "Freeze Time"): "freeze time", (sid, "freeze duration"): "freeze duration"}
    assert r.llm.calls == 1  # only the genuinely different wording went to the judge
    fresh = make().resolve_attributes([("ent:step:zz-test-nothing", "x", "Cut_Off Time")])
    assert fresh == {("ent:step:zz-test-nothing", "Cut_Off Time"): "cut off time"}


def test_conditions_resolve_to_condition_entities_same_wording_family_only(make, judged):
    calls, rule = judged
    rule["fn"] = lambda case: next((c.id for c in case.candidates if "port" in c.name.casefold()
                                    and "port" in case.name.casefold()), None)
    r = make()
    port = r.one(Mention("ZZ Test port container orders", "condition"), SRC)
    same = make().one(Mention("ZZ Test port orders", "condition"), SRC)
    retail = make().one(Mention("ZZ Test retail orders", "condition"), SRC)
    assert same.id == port.id and retail.id != port.id and port.kind == "condition"


def test_resolve_extraction_end_to_end_and_idempotent(make, repo, judged):
    bundle = ExtractionResult(
        claims=[gated(subject_name="ZZ Test Tour plan freeze", subject_kind="step", attribute="Freeze_Time", where="ZZ Test Hamburg",
                      for_what=["ZZ Test port orders"], speaker_person=None, speaker_role=None),
                gated(subject_name="ZZ Test Aylin", subject_kind="person", attribute="role",
                      value="ZZ Test Dispatch Team Lead", passage="Aylin is the Dispatch Team Lead")],
        entities=[ExtractedEntity(name="ZZ Test Tour plan freeze", kind="step", description="Freezes the plan", aliases=["ZZ Test the freeze"])],
        relations=[Relation(from_name="ZZ Test Tour plan freeze", from_kind="step", relation="PART_OF", to_name="ZZ Test Route planning",
                            to_kind="process", order=3, passage="p", chunk=0),
                   Relation(from_name="ZZ Test Tour plan freeze", from_kind="step", relation="OWNED_BY", to_name="ZZ Test Planner",
                            to_kind="role", order=None, passage="p", chunk=0),
                   Relation(from_name="ZZ Test Tour plan freeze", from_kind="step", relation="OWNED_BY",
                            to_name="ZZ Test Some Document", to_kind="document", order=None, passage="p", chunk=0)])
    first = resolve_extraction(make(), SRC, bundle)
    rc = first.claims[0]
    assert len(first.claims) == 1  # the role claim became HAS_ROLE
    assert rc.attribute == "freeze time" and rc.scope == "ZZ Test Hamburg · ZZ Test port orders"
    assert rc.scope_key == "ent:location:zz-test-hamburg|ent:condition:zz-test-port-orders"
    assert (rc.speaker_person_id, rc.speaker_role_id) == ("ent:person:zz-test-felix", "ent:role:zz-test-dispatcher")
    subj = repo.read("Entity", rc.subject_id)
    assert {(e["type"], e["id"]) for e in subj["out"]} == {("PART_OF", "ent:process:zz-test-route-planning"),
                                                           ("OWNED_BY", "ent:role:zz-test-planner")}
    assert [e["rel"] for e in subj["out"] if e["type"] == "PART_OF"] == [{"order": 3}]
    assert repo.find_entities_by_key("zz-test-some-document") == []  # an owner must be a role or department
    assert subj["node"].description == "Freezes the plan" and "ZZ Test the freeze" in subj["node"].aliases
    assert repo.traverse("Entity", "ent:person:zz-test-aylin", "HAS_ROLE")[0]["id"] == "ent:role:zz-test-dispatch-team-lead"
    assert ALL in {n["id"] for n in repo.traverse("Entity", "ent:role:zz-test-planner", "MEMBER_OF")}
    n_entities = repo._run("MATCH (n:Entity) WHERE n.id CONTAINS 'zz-test' RETURN count(n) AS c")[0]["c"]
    second = make()
    again = resolve_extraction(second, SRC, bundle)
    assert second.created == [] and again.claims[0].subject_id == rc.subject_id
    assert repo._run("MATCH (n:Entity) WHERE n.id CONTAINS 'zz-test' RETURN count(n) AS c")[0]["c"] == n_entities


def test_an_audience_name_is_found_by_name_or_alias_a_role_first_and_never_created(make, repo, judged):
    calls, _ = judged
    r = make()
    role = r.one(Mention("ZZ Test Truck Driver", "role", aliases=("ZZ Test Drivers",)), SRC)
    r.one(Mention("ZZ Test Drivers", "group"), SRC)  # an empty group of the same name
    assert r.find_audience("ZZ Test Drivers").id == role.id
    assert r.find_audience("ZZ Test Truck Driver (ZZ Test Fleet)").id == role.id  # the department in brackets
    before = repo.find_entities_by_key("zz-test-own-decision")
    assert r.find_audience("ZZ Test own decision") is None and before == repo.find_entities_by_key("zz-test-own-decision")
    assert calls == [] or all("own decision" in n for c in calls for n in c)  # the judge is asked only for candidates


def test_an_audience_by_meaning_needs_the_judge_to_say_same(make, repo, judged):
    _, rule = judged
    r = make()
    role = r.one(Mention("ZZ Test Dispatch Team Lead", "role"), SRC)
    rule["fn"] = lambda case: None
    assert r.find_audience("ZZ Test Dispatch Team Leads") is None  # similar, but the judge did not say same
    rule["fn"] = lambda case: next((c.id for c in case.candidates if c.id == role.id), None)
    assert r.find_audience("ZZ Test Dispatch Team Leads").id == role.id
