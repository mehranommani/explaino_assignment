"""The export, the fact listing and the dropped list on an in-memory graph. The company is made up; a
secret source (only the chief may read it) sits next to an open one, and every test looks for what must
not leave: its id, its text, its facts, a free-text reason that names it."""

from datetime import date

import pytest

from kg.export.service import Exporter, NotAllowed, NotFound
from kg.graph.models import Entity, Fact, Source

EVERYONE, CHIEF, DRIVER = "ent:group:everyone", "ent:role:chief", "ent:role:driver"
OFFICE, PLANNER = "ent:group:process-office", "ent:role:planner"
FREEZE, SECRET = "ent:step:freeze", "ent:step:secret-plan"
SECRET_TEXT = "the secret plan starts at the freeze"


def fact(fid, subject=FREEZE, **kw):
    base = dict(id=fid, kind="rule", statement=f"statement {fid}", attribute="freeze time", value="17:00",
                status="valid", subject_id=subject, recorded_on=date(2026, 12, 14), valid_from=date(2026, 5, 4),
                authority="stated by Head in SRC-A", origin_source="SRC-A", stated_by_person="Hanna")
    return Fact(**{**base, **kw})


class Repo:
    """The reads the exporter makes. Sources and facts carry their audience, as the real graph does."""

    def __init__(self):
        e = {EVERYONE: ("group", "Everyone"), OFFICE: ("group", "Process Office"), CHIEF: ("role", "Head"),
             DRIVER: ("role", "Truck Driver"), PLANNER: ("role", "Process Manager"), FREEZE: ("step", "Tour freeze"),
             SECRET: ("step", "Secret plan")}
        self.entities = {i: Entity(id=i, kind=k, name=n, aliases=["Driver"] if i == DRIVER else []) for i, (k, n) in e.items()}
        self.entities[FREEZE].description, self.entities[FREEZE].created_by_source = "when the plan is frozen", "SRC-A"
        self.entities[SECRET].description, self.entities[SECRET].created_by_source = SECRET_TEXT, "SRC-S"
        self.member = {CHIEF: [EVERYONE], DRIVER: [EVERYONE], PLANNER: [OFFICE, EVERYONE], OFFICE: [EVERYONE]}
        self.sources = {
            "SRC-A": Source(id="SRC-A", kind="process_document", title="Open", date=date(2026, 3, 1), content="open text",
                            dropped=[{"statement": "the cafe is nice", "type": "small_talk"}]),
            "SRC-S": Source(id="SRC-S", kind="interview_transcript", title="Secret", date=date(2026, 5, 6),
                            replaces="SRC-A", content=SECRET_TEXT, dropped=[{"statement": "a rumour", "type": "anecdote"}]),
        }
        self.audience = {"SRC-A": [EVERYONE], "SRC-S": [CHIEF]}
        self.facts = [fact("f-old", status="superseded", value="17:30", valid_from=date(2026, 3, 1), valid_to=date(2026, 5, 3)),
                      fact("f-open"), fact("f-prac", kind="practice", attribute="slip", value="15 min late"),
                      fact("f-mixed", value="16:45", origin_source="SRC-S", authority="stated by Hanna in SRC-S"),
                      fact("f-secret", subject=SECRET, attribute="start", value="at the freeze", origin_source="SRC-S",
                           statement=SECRET_TEXT)]
        self.stated = {"f-old": ["SRC-A"], "f-open": ["SRC-A"], "f-prac": ["SRC-A"], "f-mixed": ["SRC-A", "SRC-S"],
                       "f-secret": ["SRC-S"]}
        self.edges = [
            ("ABOUT", "Fact", "f-open", "Entity", FREEZE, {}),
            ("ABOUT", "Fact", "f-secret", "Entity", SECRET, {}),
            ("STATED_IN", "Fact", "f-mixed", "Source", "SRC-A", {"passage": "open passage"}),
            ("STATED_IN", "Fact", "f-mixed", "Source", "SRC-S", {"passage": SECRET_TEXT}),
            ("CONFLICTS_WITH", "Fact", "f-open", "Fact", "f-mixed", {"reason": "stated by Hanna in SRC-S"}),
            ("CONFLICTS_WITH", "Fact", "f-open", "Fact", "f-secret", {"reason": "x"}),
            ("REPLACES", "Fact", "f-open", "Fact", "f-old", {"valid_from": date(2026, 5, 4)}),
            ("MEMBER_OF", "Entity", PLANNER, "Entity", OFFICE, {"source_id": "SRC-S"}),
            ("MEMBER_OF", "Entity", DRIVER, "Entity", EVERYONE, {"source_id": "SRC-A"}),
            ("PART_OF", "Entity", SECRET, "Entity", FREEZE, {"order": 2}),
            ("REPLACES", "Source", "SRC-S", "Source", "SRC-A", {}),
            ("VISIBLE_TO", "Source", "SRC-A", "Entity", EVERYONE, {}),
            ("VISIBLE_TO", "Source", "SRC-S", "Entity", CHIEF, {}),
        ]
        self.content_asked: list[str] = []

    def find_entities_by_key(self, key):
        return [e for e in self.entities.values() if key in e.keys]

    def group_ids_of(self, entity_id):
        return self.member.get(entity_id, [])

    def source_audiences(self):
        return self.audience

    def fact_sources(self, fact_ids):
        return [{"fact_id": f, "source_id": s, "title": self.sources[s].title, "kind": self.sources[s].kind,
                 "date": self.sources[s].date, "rel": {"passage": f"passage of {f} in {s}"}, "audience": self.audience[s]}
                for f in fact_ids for s in self.stated[f]]

    def all_entities(self):
        return list(self.entities.values())

    def all_facts(self):
        return list(self.facts)

    def facts_by_subjects(self, ids):
        return [f for f in self.facts if f.subject_id in ids]

    def get_entity(self, entity_id):
        return self.entities.get(entity_id)

    def sources_by_id(self, ids, with_content=False):
        if with_content:
            self.content_asked += ids
        return [self.sources[i].model_copy(update={} if with_content else {"content": ""}) for i in ids]

    def all_relationships(self):
        return [{"type": t, "from_label": fl, "from_id": f, "to_label": tl, "to_id": o, "rel": p}
                for t, fl, f, tl, o, p in self.edges]


@pytest.fixture
def repo():
    return Repo()


@pytest.fixture
def ex(repo):
    return Exporter(repo, ["Head", "Process Office"])


def ids(items):
    return {i.id for i in items}


def test_a_driver_gets_no_secret_fact_source_or_text(ex):  # T-PERM-08
    out = ex.export("Driver")
    assert ids(out.facts) == {"f-old", "f-open", "f-prac", "f-mixed"} and ids(out.sources) == {"SRC-A"}
    dump = out.model_dump_json()
    assert "SRC-S" not in dump and SECRET_TEXT not in dump and "rumour" not in dump and "f-secret" not in dump


def test_the_chief_gets_every_fact_source_entity_and_edge(ex, repo):  # T-PERM-08
    out = ex.export("Head")
    assert ids(out.facts) == {f.id for f in repo.facts} and ids(out.sources) == {"SRC-A", "SRC-S"}
    assert ids(out.entities) == set(repo.entities) and len(out.relationships) == len(repo.edges)


def test_a_fact_from_a_visible_and_a_hidden_source_shows_only_the_visible_one_and_blanks_the_origin(ex):  # T-PERM-08
    mixed = next(f for f in ex.export("Driver").facts if f.id == "f-mixed")
    assert [s.source_id for s in mixed.sources] == ["SRC-A"]
    assert mixed.authority == "" and mixed.stated_by_person is None
    assert next(f for f in ex.export("Head").facts if f.id == "f-mixed").authority == "stated by Hanna in SRC-S"


def test_an_unknown_role_gets_nothing_at_all(ex):  # T-PERM-02
    out = ex.export("Stranger")
    assert not out.reader.known
    assert out.entities == out.facts == out.sources == out.relationships == []
    assert ex.facts("Stranger").count == 0


def test_an_edge_is_kept_only_when_both_ends_are_visible(ex):  # T-PERM-08
    edges = {(r.type, r.from_id, r.to_id) for r in ex.export("Driver").relationships}
    assert ("ABOUT", "f-open", FREEZE) in edges and ("PART_OF", SECRET, FREEZE) in edges
    assert not any("f-secret" in e or "SRC-S" in e for e in edges)
    assert ("STATED_IN", "f-mixed", "SRC-A") in edges and ("STATED_IN", "f-mixed", "SRC-S") not in edges


def test_edge_properties_are_data_only_and_name_only_visible_sources(ex):  # T-PERM-08
    by_type = {(r.type, r.from_id): r.properties for r in ex.export("Driver").relationships}
    assert by_type[("CONFLICTS_WITH", "f-open")] == {}  # the reason names SRC-S
    assert by_type[(("MEMBER_OF"), PLANNER)] == {} and by_type[("MEMBER_OF", DRIVER)] == {"source_id": "SRC-A"}
    assert by_type[("REPLACES", "f-open")] == {"valid_from": date(2026, 5, 4)} and by_type[("PART_OF", SECRET)] == {"order": 2}
    assert "passage" not in by_type[("STATED_IN", "f-mixed")]


def test_an_entity_made_by_a_hidden_source_keeps_its_name_but_not_its_description_or_origin(ex):  # T-PERM-08
    driver = {e.id: e for e in ex.export("Driver").entities}
    assert driver[SECRET].name == "Secret plan" and driver[SECRET].description == "" and driver[SECRET].created_by_source is None
    assert driver[FREEZE].description and driver[FREEZE].created_by_source == "SRC-A"
    assert {e.id: e for e in ex.export("Head").entities}[SECRET].description == SECRET_TEXT


def test_a_source_does_not_name_a_hidden_source_it_replaces(ex):  # T-PERM-08
    assert ex.export("Head").sources[1].replaces == "SRC-A"
    assert all(s.replaces is None for s in ex.export("Driver").sources)


def test_source_text_comes_only_on_request_and_never_for_a_hidden_source(ex, repo):  # T-PERM-08
    assert all(s.content is None for s in ex.export("Head").sources) and repo.content_asked == []
    assert {s.id: s.content for s in ex.export("Driver", include_content=True).sources} == {"SRC-A": "open text"}
    assert repo.content_asked == ["SRC-A"]


def test_the_dropped_list_never_leaves_with_the_export(ex):  # T-PERM-08
    assert "rumour" not in ex.export("Head", include_content=True).model_dump_json()


def test_listing_filters_by_status_kind_and_entity(ex):  # T-PERM-08
    assert {i.id for i in ex.facts("Head", status="superseded").facts} == {"f-old"}
    assert {i.id for i in ex.facts("Head", kind="practice").facts} == {"f-prac"}
    assert {i.id for i in ex.facts("Head", entity="tour FREEZE").facts} == {"f-old", "f-open", "f-prac", "f-mixed"}
    assert {i.id for i in ex.facts("Head", entity=SECRET).facts} == {"f-secret"}


def test_listing_by_date_keeps_the_facts_in_force_then(ex):  # T-TIME-04
    assert {i.id for i in ex.facts("Head", entity=FREEZE, as_of=date(2026, 4, 1)).facts} == {"f-old"}
    assert {i.id for i in ex.facts("Head", entity=FREEZE, as_of=date(2026, 6, 1)).facts} == {"f-open", "f-prac", "f-mixed"}


def test_listing_hides_what_the_reader_may_not_see_even_when_asked_by_entity(ex):  # T-PERM-08
    assert ex.facts("Driver", entity=SECRET).facts == []
    listing = ex.facts("Driver")
    assert listing.count == 4 and "f-secret" not in {i.id for i in listing.facts}
    assert [i.subject for i in listing.facts] == ["Tour freeze"] * 4 and listing.facts[0].sources


def test_listing_an_entity_nobody_knows_is_not_found(ex):
    with pytest.raises(NotFound):
        ex.facts("Head", entity="Nothing like it")


def test_the_dropped_list_is_for_admins_who_may_see_the_source(ex):  # T-PERM-08
    assert ex.dropped("Head", None, "SRC-S").dropped == [{"statement": "a rumour", "type": "anecdote"}]
    assert ex.dropped("Process Manager", None, "SRC-A").dropped[0]["type"] == "small_talk"  # a member of a listed group


def test_the_dropped_list_is_refused_to_everyone_else(ex):  # T-PERM-08
    with pytest.raises(NotAllowed):
        ex.dropped("Driver", None, "SRC-A")
    with pytest.raises(NotAllowed):
        ex.dropped("Stranger", None, "SRC-A")


def test_an_admin_who_may_not_see_the_source_gets_not_found_like_for_a_missing_one(ex):  # T-PERM-08
    with pytest.raises(NotFound):
        ex.dropped("Process Manager", None, "SRC-S")
    with pytest.raises(NotFound):
        ex.dropped("Head", None, "SRC-MISSING")


def test_nobody_is_admin_when_the_configured_names_match_nothing(repo):
    with pytest.raises(NotAllowed):
        Exporter(repo, ["Nobody Like This"]).dropped("Head", None, "SRC-A")
