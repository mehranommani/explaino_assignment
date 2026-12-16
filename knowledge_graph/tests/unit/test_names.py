
from kg.graph.models import Entity
from kg.ingest.judge import JudgeAnswer, MentionCase, Verdict, judge_attributes, judge_entities
from kg.ingest.names import (
    attribute_tokens,
    compatible,
    is_company_wide,
    name_key,
    normalise_attribute,
    split_person,
    split_role,
)
from kg.ingest.resolve_source import role_claims_to_relations
from kg.llm.fake import FakeProvider
from tests.helpers import gated


def test_name_key_ignores_titles_case_umlauts_and_spacing():
    assert name_key("Dr. Ingrid  Hallvorsen") == name_key("ingrid hallvorsen") == "ingrid-hallvorsen"
    assert name_key("Köhlbrand Bridge") == "koehlbrand-bridge"
    assert name_key("Dr.") == "dr"  # a lone title is not stripped to nothing


def test_split_role_and_person():
    assert split_role("Process Manager (Process Office)") == ("Process Manager", "Process Office")
    assert split_role("Head of Logistics") == ("Head of Logistics", None)
    assert split_person("Dr. Ingrid Hallvorsen (Head of Logistics)") == ("Dr. Ingrid Hallvorsen", "Head of Logistics")


def test_kinds_roles_persons_locations_and_groups_never_merge_but_other_kinds_may():
    assert compatible("step", "process") and compatible("Order Type", "condition")
    assert not compatible("role", "person") and not compatible("role", "group") and not compatible("location", "step")
    assert compatible("role", "role")


def test_company_wide_words():
    assert is_company_wide("company-wide") and is_company_wide(" Company wide ") and is_company_wide(None)
    assert not is_company_wide("Hamburg")


def test_attribute_normalisation_and_word_order():
    assert normalise_attribute("freeze_time") == "freeze time"
    assert attribute_tokens("time of freeze") == attribute_tokens("Freeze Time")
    assert attribute_tokens("freeze duration") != attribute_tokens("freeze time")


def test_person_role_claims_become_has_role_relations():
    role = gated(subject_name="Aylin Demirtas", subject_kind="person", attribute="Role",
                 value="Dispatch Team Lead (Hamburg)", passage="Aylin is the Dispatch Team Lead")
    other = gated()
    kept, relations = role_claims_to_relations([role, other])
    assert kept == [other]
    assert [(r.from_name, r.relation, r.to_name, r.to_kind) for r in relations] == [
        ("Aylin Demirtas", "HAS_ROLE", "Dispatch Team Lead", "role")]


def entity(i, name):
    return Entity(id=f"ent:x:{i}", kind="x", name=name)


def test_judge_only_accepts_offered_ids_and_missing_decisions_mean_no():
    cases = [MentionCase("a", "x", "", "c", [entity(1, "A")]), MentionCase("b", "x", "", "c", [entity(2, "B")]),
             MentionCase("c", "x", "", "c", [entity(3, "C")])]
    reply = {"decisions": [{"mention": 0, "reason": "", "relation": "same", "match": "ent:x:1"},
                           {"mention": 1, "reason": "made up", "relation": "same", "match": "ent:x:999"}]}
    assert judge_entities(FakeProvider(json_reply=reply), cases) == [JudgeAnswer("ent:x:1", Verdict.SAME), None, None]


def test_judge_answers_instance_of_and_different_drops_any_id():
    cases = [MentionCase("Exception X-1", "thing", "", "c", [entity(1, "location exception")]),
             MentionCase("b", "x", "", "c", [entity(2, "B")])]
    reply = {"decisions": [{"mention": 0, "reason": "one exception of the class", "relation": "instance_of",
                            "match": "ent:x:1"},
                           {"mention": 1, "reason": "unrelated", "relation": "different", "match": "ent:x:2"}]}
    assert judge_entities(FakeProvider(json_reply=reply), cases) == [JudgeAnswer("ent:x:1", Verdict.INSTANCE_OF),
                                                                      None]


def test_judge_batches_large_inputs():
    fake = FakeProvider(json_reply=lambda t, m, s: {"decisions": []})
    judge_entities(fake, [MentionCase(str(i), "x", "", "c", [entity(i, "A")]) for i in range(40)])
    assert fake.calls == 3  # 15 + 15 + 10
    fake2 = FakeProvider(json_reply={"decisions": [{"item": 0, "match": "freeze time"}, {"item": 1, "match": "nope"}]})
    items = [("Plan", "time of freeze", ["freeze time"]), ("Plan", "x", ["freeze time"])]
    assert judge_attributes(fake2, items) == ["freeze time", None]


def test_alias_hygiene():
    from kg.ingest.resolve import good_alias
    assert good_alias("freeze", "step") and good_alias("Segun", "person")
    assert not good_alias("my hall", "role") and not good_alias("we in the warehouse", "location")
    assert not good_alias("dispatcher", "person") and good_alias("dispatcher", "role")


def test_the_judge_sees_the_facts_stored_about_each_candidate():
    seen = []

    def fake(task, messages, schema):
        seen.append(messages[-1]["content"])
        return {"decisions": [{"mention": 0, "reason": "r", "relation": "same", "match": "ent:x:1"}]}

    case = MentionCase("Freeze rule", "thing", "", "The rule today is 17:30", [entity(1, "tour plan freeze")],
                       {"ent:x:1": ["The plan is frozen at 17:30.", "Changes need sign-off."]})
    assert judge_entities(FakeProvider(fake), [case]) == [JudgeAnswer("ent:x:1", Verdict.SAME)]
    assert "FACTS: The plan is frozen at 17:30. | Changes need sign-off." in seen[0]


def test_an_alias_never_takes_the_own_name_of_another_entity():
    from kg.ingest.resolve import Resolver

    roles = [Entity(id="ent:role:1", kind="role", name="Transport Dispatcher"),
             Entity(id="ent:role:2", kind="role", name="dispatcher", aliases=["dispatch office"])]

    class Repo:
        def find_entities_by_key(self, key):
            return [e for e in roles if key in e.keys]

    r = Resolver(Repo(), None, embed_fn=lambda texts: [[0.0] for _ in texts], kinds=object())
    assert r._is_name_of_other("Transport Dispatcher", "role", "ent:role:2")
    assert not r._is_name_of_other("Transport Dispatcher", "role", "ent:role:1")  # its own name
    assert not r._is_name_of_other("dispatch office", "role", "ent:role:1")  # only an alias elsewhere
