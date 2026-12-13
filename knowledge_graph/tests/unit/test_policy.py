from datetime import date

from kg.graph.models import Source
from kg.ingest.policy import (
    ATTRIBUTES,
    GOVERNANCE,
    VIA,
    least_privilege,
    policy_attribute,
    policy_fact,
    valid_value,
    via_of,
)
from kg.ingest.prompts import SYSTEM
from kg.ingest.resolve_source import ResolvedClaim
from tests.helpers import gated

TODAY = date(2026, 12, 14)
DOC = Source(id="GOV-1", kind="process_document", status="approved", date=date(2026, 2, 2),
             effective_from=date(2026, 2, 9), visible_to=["all employees"])


def rc(**kw):
    claim = gated(rule_class=GOVERNANCE, subject_kind="rule_class", subject_name="company-wide rule",
                  attribute="may be changed by", value="Head of Logistics", principle="G1", **kw)
    return ResolvedClaim(claim=claim, subject_id="ent:rule_class:company-wide-rule", attribute="may be changed by",
                         location_id=None, condition_ids=[], scope_key="company-wide", scope="company-wide",
                         speaker_person_id=None, speaker_role_id=None)


def test_policy_attributes_are_the_ones_the_extraction_prompt_names():  # T-POL-01
    assert all(f'"{a}"' in SYSTEM for a in ATTRIBUTES) and all(f'"{v}"' in SYSTEM for v in VIA)


def test_attribute_wording_maps_to_the_policy_vocabulary():
    assert policy_attribute("who may change") is None
    assert policy_attribute("may be changed by") == "may be changed by"
    assert policy_attribute("Changed By May Be") == "may be changed by"
    assert policy_attribute("limited to own location") == "limited to own location"


def test_governance_claim_becomes_a_valid_policy_fact_from_the_effective_date():  # T-POL-02
    f = policy_fact(rc(), DOC, TODAY)
    assert (f.attribute, f.value, f.status, f.kind) == ("may be changed by", "Head of Logistics", "valid", "rule")
    assert f.valid_from == date(2026, 2, 9) and f.authority_rule == "G1" and f.visible_to == ["all employees"]
    assert f.id == policy_fact(rc(), DOC, TODAY).id


def test_other_claims_are_not_policy_facts():
    other = rc()
    other.claim = other.claim.model_copy(update={"rule_class": "company-wide rule"})
    assert policy_fact(other, DOC, TODAY) is None
    odd = rc()
    odd.attribute = "freeze time"
    assert policy_fact(odd, DOC, TODAY) is None


def test_how_a_change_arrives():  # T-POL-03
    interview = Source(id="I", kind="interview_transcript")
    assert via_of(interview, ["LOG-2026-009"]) == "decision note"
    assert via_of(interview, ["CR-2026-031"]) == "change request"
    assert via_of(DOC, []) == "approved document version"
    assert via_of(interview, []) == "explicit statement"


def test_values_must_fit_their_attribute():  # T-POL-12
    assert valid_value("may be changed by", "Head of Logistics") and valid_value("may be proposed by", "all employees")
    assert not valid_value("may be changed by", "explicit statement")
    assert not valid_value("approved by", "nobody (Dispatch Team Lead)")
    assert valid_value("changed via", "Decision note") and not valid_value("changed via", "Head of Logistics")
    assert valid_value("limited to own location", "yes") and not valid_value("limited to own location", "mostly")


def test_only_claims_about_a_kind_of_rule_become_policy_facts():
    prose = rc()
    prose.claim = prose.claim.model_copy(update={"subject_kind": "thing"})
    assert policy_fact(prose, DOC, TODAY) is None
    mechanism = rc()
    mechanism.claim = mechanism.claim.model_copy(update={"value": "explicit statement"})
    assert policy_fact(mechanism, DOC, TODAY) is None


def test_a_role_listed_as_proposer_and_changer_keeps_only_the_weaker_right():  # T-POL-13
    items = [("c", "may be changed by", "Chief"), ("c", "may be changed by", "Lead"),
             ("c", "may be proposed by", "lead"), ("c", "may be proposed by", "Crew"),
             ("d", "may be changed by", "Lead")]
    assert least_privilege(items) == {("c", "may be changed by", "Lead")}
