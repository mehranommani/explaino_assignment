"""Roles, rule classes and principles here are made up on purpose: the policy code must not know any."""

from datetime import date

import pytest

from kg.graph.ids import entity_id, fact_id
from kg.graph.models import Entity, Fact
from kg.ingest import policy as policy_module
from kg.ingest.policy import Policy

pytestmark = pytest.mark.integration

D = date(2026, 6, 1)
P = "ZZ Test "


@pytest.fixture
def world(repo, track):
    ents: dict[str, Entity] = {}

    def entity(kind, name):
        e = Entity(id=entity_id(kind, P + name), kind=kind, name=P + name)
        repo.upsert_entity(e)
        track(e.id)
        ents[name] = e
        return e

    def rule(cls, attribute, value, principle=None, **kw):
        subject = ents[cls]
        fid = fact_id(subject.id, attribute, "company-wide", value + str(kw), "rule")
        repo.upsert_fact(Fact(id=fid, kind="rule", statement=f"{cls} {attribute} {value}", attribute=attribute,
                              value=value, status=kw.pop("status", "valid"), recorded_on=D,
                              authority_rule=principle, **kw))
        repo.relate("Fact", fid, "ABOUT", "Entity", subject.id)
        track(fid)

    for name in ("Chief", "Lead", "Keeper", "Office", "Crew"):
        entity("role", name)
    everyone = entity("group", "Everyone")
    repo.relate("Entity", ents["Crew"].id, "MEMBER_OF", "Entity", everyone.id)
    repo.relate("Entity", ents["Lead"].id, "MEMBER_OF", "Entity", everyone.id)
    for cls in ("big rule", "local exception", "inner routine", "plain talk", "wording", "detail", "qualified"):
        entity("rule_class", cls)
    rule("qualified", "limited to own location", "yes")  # a qualifier alone, as one document can leave it
    rule("qualified", "changed via", "decision note")
    for via in ("decision note", "explicit statement", "approved document version"):
        rule("big rule", "changed via", via, "A1")
    rule("big rule", "may be changed by", P + "Chief", "A1")
    rule("big rule", "may be proposed by", P + "Everyone", "A5")
    rule("big rule", "approved by", P + "Chief", "A5")
    rule("local exception", "may be proposed by", P + "Lead", "A2")
    rule("local exception", "limited to own location", "yes", "A2")
    rule("local exception", "approved by", P + "Chief", "A2")
    rule("inner routine", "may be changed by", P + "Keeper", "A3")
    rule("inner routine", "limited to own location", "yes", "A3")
    rule("plain talk", "may be changed by", "nobody", "A4")
    rule("detail", "may be changed by", "nobody", "A4")  # misfiled by the model: must not be read
    rule("wording", "approved by", P + "Chief", "A6", status="superseded", valid_to=date(2026, 8, 31))
    rule("wording", "approved by", P + "Office", "A6", valid_from=date(2026, 9, 1))
    return Policy(repo), ents


def check(world, role, cls, change, on=D, **kw):
    policy, ents = world
    return policy.check(ents[role].id, P + cls, change, on, **kw)


def test_the_head_may_change_the_big_rule_by_a_recognised_way_only(world):
    for via in ("explicit statement", "decision note", "approved document version"):
        v = check(world, "Chief", "big rule", "changes", via=via)
        assert (v.result, v.principle) == ("allowed", "A1")
    assert check(world, "Chief", "big rule", "changes", via="change request").result == "not_allowed"
    assert check(world, "Chief", "big rule", "changes").result == "allowed"  # way not known: not held against them


def test_a_driver_cannot_change_rules_by_describing_them(world):
    v = check(world, "Crew", "big rule", "changes", via="explicit statement")
    assert (v.result, v.principle) == ("not_allowed", "A1") and "Chief" in v.reason
    v = check(world, "Crew", "plain talk", "changes")
    assert (v.result, v.principle) == ("not_allowed", "A4")


def test_a_team_lead_proposes_an_exception_for_their_own_location_only(world):
    here = "ent:location:zz-test-hamburg"
    v = check(world, "Lead", "local exception", "changes", claim_location_id=here, speaker_location_id=here)
    assert (v.result, v.principle, v.approver) == ("needs_approval", "A2", P + "Chief")
    other = check(world, "Lead", "local exception", "changes", claim_location_id=here,
                  speaker_location_id="ent:location:zz-test-berlin")
    assert other.result == "not_allowed"
    assert check(world, "Lead", "local exception", "changes").result == "not_allowed"  # company-wide claim


def test_a_warehouse_manager_changes_their_own_procedures_alone(world):
    here = "ent:location:zz-test-hamburg"
    v = check(world, "Keeper", "inner routine", "changes", claim_location_id=here, speaker_location_id=here)
    assert (v.result, v.principle) == ("allowed", "A3")
    assert check(world, "Keeper", "inner routine", "changes", claim_location_id=here,
                 speaker_location_id="ent:location:zz-test-munich").result == "not_allowed"


def test_only_the_named_role_approves(world):
    assert check(world, "Chief", "big rule", "approves").result == "allowed"
    assert check(world, "Lead", "big rule", "approves").result == "not_allowed"


def test_anybody_in_the_named_group_may_propose_and_the_approver_is_named(world):
    for role in ("Crew", "Lead"):
        v = check(world, role, "big rule", "proposes")
        assert (v.result, v.principle, v.approver) == ("allowed", "A5", P + "Chief")
    assert check(world, "Keeper", "big rule", "proposes").result == "not_allowed"  # not in the group


def test_a_confirmation_is_always_fine_and_an_unknown_class_has_no_policy(world):
    assert check(world, "Crew", "big rule", "confirms_unchanged").result == "allowed"
    assert check(world, "Chief", "no such class", "changes").result == "no_policy"


def test_policy_lines_that_name_nobody_are_not_a_policy(world):
    assert check(world, "Crew", "qualified", "changes").result == "no_policy"  # the rule is taken, not made a habit


def test_who_approves_a_kind_of_rule_may_also_state_it_and_others_still_only_propose(world):
    here = "ent:location:zz-test-hamburg"
    v = check(world, "Chief", "local exception", "changes", via="approved document version")
    assert (v.result, v.principle) == ("allowed", "A2")
    lead = check(world, "Lead", "local exception", "changes", claim_location_id=here, speaker_location_id=here)
    assert lead.result == "needs_approval"
    assert check(world, "Crew", "local exception", "changes").result == "not_allowed"
    assert check(world, "Chief", "inner routine", "changes").result == "not_allowed"  # approves nothing there


def test_a_class_that_inherits_is_judged_as_the_class_it_follows(world, monkeypatch):
    assert check(world, "Chief", "detail", "changes").result == "not_allowed"  # its own (misfiled) policy
    monkeypatch.setitem(policy_module.INHERITS, P + "detail", P + "big rule")
    v = check(world, "Chief", "detail", "changes", via="approved document version")
    assert (v.result, v.principle) == ("allowed", "A1")
    assert check(world, "Crew", "detail", "changes").result == "not_allowed"
    assert check(world, "Chief", "no such class", "changes").result == "no_policy"


def test_anybody_may_file_a_change_request_and_the_approver_decides(world):
    here = "ent:location:zz-test-hamburg"
    v = check(world, "Keeper", "local exception", "proposes", via="change request",
              claim_location_id=here, speaker_location_id=here)
    assert (v.result, v.principle, v.approver) == ("allowed", "A2", P + "Chief")
    assert check(world, "Keeper", "local exception", "proposes", via="explicit statement").result == "not_allowed"
    assert check(world, "Keeper", "plain talk", "proposes", via="change request").result == "not_allowed"  # no approver


def test_a_later_governance_source_changes_the_answer_from_its_date_only(world):
    assert check(world, "Chief", "wording", "approves", date(2026, 8, 31)).result == "allowed"
    assert check(world, "Office", "wording", "approves", date(2026, 8, 31)).result == "not_allowed"
    assert check(world, "Office", "wording", "approves", date(2026, 9, 1)).result == "allowed"
    assert check(world, "Chief", "wording", "approves", date(2026, 9, 1)).result == "not_allowed"


def test_a_proposed_policy_fact_has_no_effect_yet(world, repo, track):
    policy, ents = world
    subject = ents["big rule"]
    fid = fact_id(subject.id, "may be changed by", "company-wide", "Crew", "rule")
    repo.upsert_fact(Fact(id=fid, kind="rule", statement="x", attribute="may be changed by", value=P + "Crew",
                          status="proposed", recorded_on=D))
    repo.relate("Fact", fid, "ABOUT", "Entity", subject.id)
    track(fid)
    assert check(world, "Crew", "big rule", "changes").result == "not_allowed"


def test_policy_values_never_create_a_role_and_an_unknown_one_is_reported(repo, track, monkeypatch):
    from kg.graph.models import Source
    from kg.ingest import resolve as resolve_module
    from kg.ingest.resolve import Resolver
    from kg.ingest.resolve_source import ResolvedClaim
    from kg.llm.fake import FakeProvider
    from tests.helpers import gated

    monkeypatch.setattr(resolve_module, "judge_entities", lambda llm, cases: [None] * len(cases))
    chief = Entity(id=entity_id("role", P + "Chief"), kind="role", name=P + "Chief")
    cls = Entity(id=entity_id("rule_class", P + "big rule"), kind="rule_class", name=P + "big rule")
    for e in (chief, cls):
        repo.upsert_entity(e)
        track(e.id)
    doc = Source(id="ZZ-TEST-GOV", kind="process_document", status="approved", date=D)

    def claim(value, **kw):
        return ResolvedClaim(claim=gated(rule_class="governance policy", subject_kind="rule_class",
                                         subject_name=cls.name, attribute="may be changed by", value=value, **kw),
                             subject_id=cls.id, attribute="may be changed by", location_id=None, condition_ids=[],
                             scope_key="company-wide", scope="company-wide", speaker_person_id=None, speaker_role_id=None)

    warnings: list[str] = []
    facts = policy_module.policy_facts(
        Resolver(repo, FakeProvider()), [claim(P + "Chief"), claim(P + "own decision"),
                                         claim("new approved version of a document",
                                               change_way="approved document version")], doc, D, warnings)
    assert sorted((f.attribute, f.value) for _, f in facts.facts) == [
        ("changed via", "approved document version"), ("may be changed by", P + "Chief"),
        ("may be changed by", P + "own decision")]
    assert repo.find_entities_by_key("zz-test-own-decision") == []  # no fake role
    assert repo.find_entities_by_key("new-approved-version-of-a-document") == []
    assert len(warnings) == 1 and "own decision" in warnings[0]


def test_a_right_with_its_way_gives_the_role_and_the_way(repo, track, monkeypatch):
    from kg.graph.models import Source
    from kg.ingest import resolve as resolve_module
    from kg.ingest.resolve import Resolver
    from kg.ingest.resolve_source import ResolvedClaim
    from kg.llm.fake import FakeProvider
    from tests.helpers import gated

    monkeypatch.setattr(resolve_module, "judge_entities", lambda llm, cases: [None] * len(cases))
    chief = Entity(id=entity_id("role", P + "Chief"), kind="role", name=P + "Chief")
    crew = Entity(id=entity_id("role", P + "Crew"), kind="role", name=P + "Crew")
    cls = Entity(id=entity_id("rule_class", P + "big rule"), kind="rule_class", name=P + "big rule")
    for e in (chief, crew, cls):
        repo.upsert_entity(e)
        track(e.id)

    def claim(attribute, value, way):
        return ResolvedClaim(claim=gated(rule_class="governance policy", subject_kind="rule_class",
                                         subject_name=cls.name, attribute=attribute, value=value, change_way=way),
                             subject_id=cls.id, attribute=attribute, location_id=None, condition_ids=[],
                             scope_key="company-wide", scope="company-wide", speaker_person_id=None, speaker_role_id=None)

    doc = Source(id="ZZ-TEST-GOV2", kind="process_document", status="approved", date=D)
    facts = policy_module.policy_facts(Resolver(repo, FakeProvider()), [
        claim("may be changed by", P + "Chief", "decision note"),
        claim("may be changed by", P + "Chief", "explicit statement"),
        claim("may be proposed by", P + "Crew", "change request")], doc, D)  # proposing is no way of changing
    assert sorted((f.attribute, f.value) for _, f in facts.facts) == [
        ("changed via", "decision note"), ("changed via", "explicit statement"),
        ("may be changed by", P + "Chief"), ("may be proposed by", P + "Crew")]
