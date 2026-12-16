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


def test_policy_attributes_are_the_ones_the_extraction_prompt_names():
    assert all(f'"{a}"' in SYSTEM for a in ATTRIBUTES) and all(f'"{v}"' in SYSTEM for v in VIA)


def test_attribute_wording_maps_to_the_policy_vocabulary():
    assert policy_attribute("who may change") is None
    assert policy_attribute("may be changed by") == "may be changed by"
    assert policy_attribute("Changed By May Be") == "may be changed by"
    assert policy_attribute("limited to own location") == "limited to own location"


def test_governance_claim_becomes_a_valid_policy_fact_from_the_effective_date():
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


def test_how_a_change_arrives():
    interview = Source(id="I", kind="interview_transcript")
    assert via_of(interview, ["LOG-2026-009"]) == "decision note"
    assert via_of(interview, ["CR-2026-031"]) == "change request"
    assert via_of(DOC, []) == "approved document version"
    assert via_of(interview, []) == "explicit statement"


def test_values_must_fit_their_attribute():
    assert valid_value("may be changed by", "Head of Logistics") and valid_value("may be proposed by", "all employees")
    assert not valid_value("may be changed by", "explicit statement")
    assert not valid_value("approved by", "nobody (Dispatch Team Lead)")
    assert valid_value("changed via", "Decision note") and not valid_value("changed via", "Head of Logistics")
    assert valid_value("limited to own location", "yes") and not valid_value("limited to own location", "mostly")


def test_only_claims_about_a_kind_of_rule_become_policy_facts():
    prose = rc()
    prose.claim = prose.claim.model_copy(update={"subject_kind": "thing"})
    assert policy_fact(prose, DOC, TODAY) is None
    prose_value = rc()
    prose_value.claim = prose_value.claim.model_copy(update={"value": "whoever is on duty (usually)"})
    assert policy_fact(prose_value, DOC, TODAY) is None


def test_a_way_given_as_the_role_is_a_way():
    mechanism = rc()
    mechanism.claim = mechanism.claim.model_copy(update={"value": "explicit statement"})
    f = policy_fact(mechanism, DOC, TODAY)
    assert (f.attribute, f.value) == ("changed via", "explicit statement")


def test_a_role_listed_as_proposer_and_changer_keeps_only_the_weaker_right():
    items = [("c", "may be changed by", "Chief"), ("c", "may be changed by", "Lead"),
             ("c", "may be proposed by", "lead"), ("c", "may be proposed by", "Crew"),
             ("d", "may be changed by", "Lead")]
    assert least_privilege(items) == {("c", "may be changed by", "Lead")}


def _with(**update):
    claim = rc()
    claim.claim = claim.claim.model_copy(update=update)
    return claim


def test_a_way_of_changing_comes_from_the_fixed_list_however_it_is_worded():
    from kg.ingest.policy import policy_point
    worded = _with(value="a written decision note with the number format LOG-YYYY-NNN", change_way="decision note")
    worded.attribute = "changed via"
    assert policy_point(worded) == ("changed via", "decision note")
    own_words = _with(value="a written decision note with the number format LOG-YYYY-NNN")
    own_words.attribute = "changed via"
    assert policy_point(own_words) == ("changed via", "decision note")  # the words of exactly one way of the list
    unclear = _with(value="whatever the team agrees on")
    unclear.attribute = "changed via"
    assert policy_point(unclear) is None


def test_a_value_names_a_way_only_if_it_holds_all_words_of_exactly_one():
    from kg.ingest.policy import way_in
    assert way_in("a new approved version of a process document") == "approved document version"
    assert way_in("Change Request") == "change request" and way_in("a decision") is None
    assert way_in("an explicit statement or a decision note") is None  # two ways: not one


def test_a_way_written_exactly_as_a_role_value_becomes_a_way_and_a_role_stays_a_role():
    from kg.ingest.policy import policy_point
    as_role = _with(value="decision note", change_way="decision note")
    assert policy_point(as_role) == ("changed via", "decision note")
    role = _with(value="Head of Logistics", change_way="decision note")  # settled against the graph later
    assert policy_point(role) == ("may be changed by", "Head of Logistics")
