"""Decision engine on synthetic claims (made-up company: roles are just ids here)."""

from datetime import date

from kg.graph.ids import scope_key
from kg.graph.models import Fact, Source
from kg.graph.vocabulary import FactStatus, Rel
from kg.ingest.decide import Action, decide
from kg.ingest.policy import Verdict
from kg.ingest.resolve_source import ResolvedClaim
from tests.helpers import gated

TODAY = date(2026, 12, 14)
SUBJ = "ent:process:plan-freeze"
ROLE = "ent:role:chief"
ALLOWED = Verdict("allowed", "the chief may change it", "G1")
REFUSED = Verdict("not_allowed", "only the chief may change it", "G1")
NOPOLICY = Verdict("no_policy", "no governance known")
HAS_APPROVER = Verdict("needs_approval", "may only propose; the chief must approve", "G2", "Chief")
PROPOSER = Verdict("allowed", "anybody may propose", "G5", "Chief")


def auth(v):
    return lambda *a, **k: v


def interview(day=date(2026, 4, 21), **kw):
    return Source(id="INT-X", kind="interview_transcript", date=day, visible_to=["Chief"], **kw)


def document(**kw):
    return Source(id="DOC-X", kind="process_document", status="approved", date=date(2026, 1, 15),
                  effective_from=date(2026, 2, 1), **kw)


def rc(loc=None, conds=(), **kw):
    key = scope_key(loc, list(conds))
    claim = gated(**{k: v for k, v in kw.items() if k not in ("attribute",)})
    return ResolvedClaim(
        claim=claim, subject_id=SUBJ, attribute=kw.get("attribute", "freeze time"), location_id=loc,
        condition_ids=list(conds), scope_key=key, scope=key.replace("|", " · "), speaker_person_id=None,
        speaker_role_id=ROLE, authority_role_id=ROLE, speaker_location_id=loc)


def fact(value="17:30", status="valid", kind="rule", key="company-wide", valid_from=date(2026, 2, 1), **kw):
    base = dict(id=f"fact:{kind}:{value}:{key}", kind=kind, statement=f"freeze {value}", attribute="freeze time",
                value=value, value_type="time", subject_id=SUBJ, scope_key=key, scope=key, status=status,
                valid_from=valid_from, valid_from_precision="day" if valid_from else "unknown", recorded_on=TODAY)
    return Fact(**{**base, **kw})


def run(claim, existing=(), verdict=ALLOWED, source=None, proposed=()):
    return decide(claim, list(existing), auth(verdict), source or interview(), TODAY, proposed)


def test_same_value_again_is_a_confirmation_not_a_second_fact():
    d = run(rc(value="17:30"), [fact()])
    assert d.action == Action.CONFIRMED and d.facts == [] and d.confirms.id == fact().id


def test_a_confirmation_never_moves_valid_from_later_and_an_earlier_document_date_moves_it_earlier():
    later = run(rc(value="17:30"), [fact()], source=document().model_copy(update={"effective_from": date(2026, 2, 9)}))
    assert later.confirms.valid_from == date(2026, 2, 1)
    earlier = run(rc(value="17:30"), [fact(valid_from=date(2026, 2, 9))], source=document())
    assert earlier.confirms.valid_from == date(2026, 2, 1)
    vague = run(rc(value="17:30"), [fact()], source=interview())
    assert vague.confirms.valid_from == date(2026, 2, 1)


def test_a_vague_earlier_date_does_not_beat_an_authoritative_one():
    claim = rc(value="17:30", proposed_valid_from="2026-05", precision="month", date_phrase="since the beginning of the month")
    d = run(claim, [fact(valid_from=date(2026, 5, 4))], source=interview(date(2026, 5, 19)))
    assert d.confirms.valid_from == date(2026, 5, 4)


def test_authorised_change_supersedes_from_the_named_day_and_recorded_differs_from_valid():
    claim = rc(value="17:00", change_type="changes", decision_refs=["LOG-2026-009"], proposed_valid_from="2026-05-04",
               precision="day", date_phrase="from 4 May 2026")
    d = run(claim, [fact()])
    new = d.facts[0]
    assert d.action == Action.SUPERSEDED and new.status == FactStatus.VALID
    assert (new.valid_from, new.recorded_on) == (date(2026, 5, 4), TODAY)
    assert [(c.fact_id, c.valid_to, c.status) for c in d.closes] == [(fact().id, date(2026, 5, 3), FactStatus.SUPERSEDED)]
    assert [(link.rel, link.to_id) for link in d.links] == [(Rel.REPLACES, fact().id)]
    assert d.based_on == ["LOG-2026-009"] and "LOG-2026-009" not in new.statement


def test_one_decision_changes_several_facts_and_leaves_an_unchanged_one():
    def point(attr, old, new, **kw):
        c = rc(attribute=attr, value=new, change_type="changes", decision_refs=["LOG-2026-009"],
               proposed_valid_from="2026-05-04", precision="day")
        return decide(c, [fact(old).model_copy(update={"attribute": attr})], auth(ALLOWED), interview(), TODAY)
    assert [point("draft window", "15:00-17:00", "15:00-16:45").action, point("freeze time", "17:30", "17:00").action,
            point("visible by", "18:00", "17:30").action] == [Action.SUPERSEDED] * 3
    same = rc(value="15:00", attribute="order cut-off", change_type="confirms_unchanged")
    assert run(same, [fact("15:00").model_copy(update={"attribute": "order cut-off"})]).action == Action.CONFIRMED


def test_a_contradiction_without_authority_is_disputed_and_the_rule_stays():
    d = run(rc(value="30 min", speaker_role="Driver"), [fact("20 min")], verdict=REFUSED)
    assert d.action == Action.DISPUTED and d.closes == []
    assert d.facts[0].status == FactStatus.DISPUTED and d.facts[0].kind == "rule" and d.facts[0].stated_by_role == "Driver"
    assert [(link.rel, link.to_id) for link in d.links] == [(Rel.CONFLICTS_WITH, fact("20 min").id)]
    assert "no authority" in d.facts[0].authority


def test_a_practice_that_differs_deviates_and_never_competes_with_the_rule():
    d = run(rc(value="17:45", statement_type="practice", claims_to_be_rule=False, speaker_role="Dispatcher"),
            [fact()], verdict=REFUSED)
    assert d.action == Action.ADDED and d.facts[0].kind == "practice" and d.facts[0].status == FactStatus.VALID
    assert [(link.rel, link.to_id) for link in d.links] == [(Rel.DEVIATES_FROM, fact().id)]


def test_a_practice_that_agrees_with_the_rule_confirms_it():
    d = run(rc(value="17:30", statement_type="practice"), [fact()], verdict=REFUSED)
    assert d.action == Action.CONFIRMED


def test_a_practice_that_only_adds_is_a_valid_practice_with_unknown_start():
    d = run(rc(value="orange flag", attribute="customs hold", statement_type="practice", date_phrase="a couple of years back"),
            [], verdict=REFUSED, source=interview(date(2026, 5, 6)))
    f = d.facts[0]
    assert d.action == Action.ADDED and (f.kind, f.status) == ("practice", FactStatus.VALID) and d.links == []
    assert (f.valid_from, f.valid_from_precision, f.known_since, f.valid_from_phrase) == (
        None, "unknown", date(2026, 5, 6), "a couple of years back")


def test_a_rule_nobody_with_authority_stated_and_nothing_contradicts_is_kept_as_a_practice():
    d = run(rc(value="x", attribute="new thing"), [], verdict=REFUSED)
    assert d.action == Action.ADDED and d.facts[0].kind == "practice" and d.facts[0].status == FactStatus.VALID


def test_new_knowledge_with_a_month_date_keeps_the_precision():
    d = run(rc(value="Fridays 14:00", attribute="tour debrief", proposed_valid_from="2026-04", precision="month",
               date_phrase="since April"), [])
    f = d.facts[0]
    assert d.action == Action.ADDED and f.status == FactStatus.VALID
    assert (f.valid_from, f.valid_from_precision, f.valid_from_phrase) == (date(2026, 4, 1), "month", "since April")


def test_a_since_date_after_the_source_date_is_rejected():
    d = run(rc(value="Fridays", attribute="tour debrief", statement_type="practice", proposed_valid_from="2026-09-01",
               precision="day"), [])
    f = d.facts[0]
    assert f.valid_from is None and f.valid_from_precision == "unknown" and f.known_since == date(2026, 4, 21)


def test_a_rule_stated_for_a_later_day_starts_then_and_the_old_value_ends_the_day_before():
    claim = rc(value="17:00", change_type="states", proposed_valid_from="2026-05-04", precision="day",
               date_phrase="from the fourth of May", decision_refs=["LOG-2026-009"])
    d = run(claim, [fact()], source=interview(date(2026, 4, 21)))
    assert d.action == Action.SUPERSEDED and d.facts[0].valid_from == date(2026, 5, 4)
    assert [(c.fact_id, c.valid_to) for c in d.closes] == [(fact().id, date(2026, 5, 3))]


def test_a_relative_date_resolved_by_the_extractor_is_stored():
    d = run(rc(value="17:00", proposed_valid_from="2026-05-04", precision="day", date_phrase="since Monday"), [],
            source=interview(date(2026, 5, 6)))
    assert d.facts[0].valid_from == date(2026, 5, 4)


def test_a_location_exception_is_added_for_its_scope_and_the_company_rule_stays():
    claim = rc(loc="ent:location:hh", conds=["ent:condition:port"], value="12:00", rule_class="location exception",
               attribute="freeze time")
    d = run(claim, [fact("15:00")], source=document())
    f = d.facts[0]
    assert d.action == Action.ADDED and d.closes == [] and f.scope_key == "ent:location:hh|ent:condition:port"
    assert [(link.rel, link.to_id) for link in d.links] == [(Rel.EXCEPTION_TO, fact("15:00").id)]


def test_a_location_interview_restating_the_company_rule_confirms_it():  # scope widening
    d = run(rc(loc="ent:location:hh", value="17:30"), [fact()])
    assert d.action == Action.CONFIRMED and d.confirms.id == fact().id and d.facts == []


def test_a_proposal_that_needs_approval_is_pending_and_changes_nothing():
    claim = rc(loc="ent:location:hh", value="20 min", change_type="proposes", decision_refs=["CR-2026-031"],
               speaker_role="Warehouse Manager", rule_class="location exception")
    d = run(claim, [fact("10 min", key="ent:location:hh")], verdict=PROPOSER)
    f = d.facts[0]
    assert d.action == Action.PENDING and d.closes == []
    assert (f.status, f.approval_state, f.approval_required_from, f.approval_ref) == (
        FactStatus.PROPOSED, "pending", "Chief", "CR-2026-031")


def test_a_team_lead_stating_an_exception_needs_approval_and_is_linked_as_exception():
    claim = rc(loc="ent:location:hh", conds=["ent:condition:port"], value="12:00", rule_class="location exception")
    d = run(claim, [fact("15:00")], verdict=HAS_APPROVER)
    assert d.action == Action.PENDING and [link.rel for link in d.links] == [Rel.EXCEPTION_TO]


def test_the_approval_makes_the_proposal_valid_and_supersedes_the_old_value():
    key = "ent:location:hh"
    proposal = fact("20 min", status="proposed", key=key, valid_from=None, approval_ref="CR-2026-031",
                    approval_state="pending", approval_required_from="Chief")
    old = fact("10 min", key=key)
    claim = rc(value="approved", attribute="status", change_type="approves", decision_refs=["CR-2026-031"],
               proposed_valid_from="2026-07-01", precision="day")
    d = run(claim, [old, proposal], proposed=[proposal], source=interview(date(2026, 6, 20)))
    new = d.facts[0]
    assert d.action == Action.SUPERSEDED and new.id == proposal.id
    assert (new.status, new.approval_state, new.valid_from) == (FactStatus.VALID, "approved", date(2026, 7, 1))
    assert [(c.fact_id, c.valid_to) for c in d.closes] == [(old.id, date(2026, 6, 30))]
    assert [(link.from_id, link.rel, link.to_id) for link in d.links] == [(proposal.id, Rel.REPLACES, old.id)]


def test_an_approval_by_someone_else_leaves_the_proposal_alone():
    proposal = fact("20 min", status="proposed", approval_ref="CR-1", valid_from=None)
    claim = rc(value="approved", attribute="status", change_type="approves", decision_refs=["CR-1"])
    d = run(claim, [proposal], proposed=[proposal], verdict=REFUSED)
    assert d.action == Action.DISPUTED and d.closes == []


def test_a_removal_with_authority_ends_the_fact_and_keeps_it_in_history():
    claim = rc(value="ended", attribute="status", change_type="ends", proposed_valid_from="2026-07-01", precision="day")
    held = fact("Fridays 14:00").model_copy(update={"attribute": "tour debrief"})
    d = run(claim, [held])
    assert d.action == Action.ENDED and d.facts == []
    assert [(c.fact_id, c.valid_to, c.status) for c in d.closes] == [(held.id, date(2026, 6, 30), FactStatus.ENDED)]


def test_a_removal_also_ends_a_practice_that_is_held_today():
    claim = rc(value="ended", attribute="existence", change_type="ends", proposed_valid_from="2026-07-17", precision="day")
    held = fact("Fridays 14:00", kind="practice").model_copy(update={"attribute": "held on"})
    d = run(claim, [held])
    assert d.action == Action.ENDED and [(c.fact_id, c.valid_to) for c in d.closes] == [(held.id, date(2026, 7, 16))]


def test_an_old_value_with_an_end_day_ends_the_old_fact_never_the_new_one_of_the_same_source():
    old, new = fact("17:30"), fact("17:00", origin_source="INT-X", valid_from=date(2026, 5, 4))
    claim = rc(value="17:30", change_type="ends", proposed_valid_from="2026-05-04", precision="day")
    d = run(claim, [old, new])
    assert d.action == Action.ENDED and [(c.fact_id, c.valid_to) for c in d.closes] == [(old.id, date(2026, 5, 3))]
    only_new = run(claim, [new])  # the old one is closed already: nothing is left to end, nothing is added
    assert only_new.action == Action.ENDED and only_new.closes == [] and only_new.facts == []


def test_a_removal_without_authority_ends_nothing():
    claim = rc(value="ended", attribute="status", change_type="ends")
    d = run(claim, [fact()], verdict=REFUSED)
    assert d.action != Action.ENDED and d.closes == []


def test_without_any_known_governance_a_change_is_disputed_and_new_knowledge_is_accepted():  # bootstrap
    assert run(rc(value="17:00", change_type="changes"), [fact()], verdict=NOPOLICY).action == Action.DISPUTED
    d = run(rc(value="x", attribute="new thing"), [], verdict=NOPOLICY)
    assert d.action == Action.ADDED and "no governance known" in d.facts[0].authority


def test_deciding_the_same_claim_twice_changes_nothing_the_second_time():  # idempotent
    first = run(rc(value="30 min", speaker_role="Driver"), [fact("20 min")], verdict=REFUSED)
    again = run(rc(value="30 min", speaker_role="Driver"), [fact("20 min"), first.facts[0]], verdict=REFUSED)
    assert again.action == Action.CONFIRMED and again.facts == []


def test_every_decision_explains_itself():
    d = run(rc(value="17:00", change_type="changes"), [fact()], source=interview())
    assert "G1" in d.facts[0].authority and "INT-X" in d.facts[0].authority and d.facts[0].authority_rule == "G1"


def test_the_approver_of_an_approved_document_counts_not_the_author():
    seen = {}

    def spy(role_id, rule_class, change_type, on, **kw):
        seen.update(role=role_id, via=kw["via"], on=on)
        return ALLOWED
    claim = rc(value="17:30")
    claim.authority_role_id = "ent:role:head"
    decide(claim, [], spy, document(), TODAY)
    assert seen == {"role": "ent:role:head", "via": "approved document version", "on": date(2026, 2, 1)}


def test_a_value_that_comes_back_is_a_new_fact_and_history_is_not_overwritten():
    old = fact("17:30", status="superseded", valid_to=date(2026, 5, 3))
    now = fact("17:00", valid_from=date(2026, 5, 4))
    d = run(rc(value="17:30", speaker_role="Driver"), [old, now], verdict=REFUSED)
    assert d.action == Action.DISPUTED and d.facts[0].id not in (old.id, now.id)
    again = run(rc(value="17:30", speaker_role="Driver"), [old, now, d.facts[0]], verdict=REFUSED)
    assert again.action == Action.CONFIRMED and again.confirms.id == d.facts[0].id
    back = run(rc(value="17:30", change_type="changes", proposed_valid_from="2026-09-01", precision="day",
                  decision_refs=["LOG-2026-020"]), [old, now])
    assert back.action == Action.SUPERSEDED and back.facts[0].id not in (old.id, now.id) and back.facts[0].status == "valid"


def test_another_item_of_a_list_adds_instead_of_contradicting_the_first():
    first = fact("lights").model_copy(update={"attribute": "check item", "id": "fact:rule:lights"})
    item = rc(attribute="check item", value="tyres", list_item=True)
    for verdict in (ALLOWED, REFUSED, NOPOLICY):
        d = run(item, [first], verdict=verdict)
        assert d.action in (Action.ADDED,) and d.facts[0].value == "tyres" and d.closes == [] and d.links == []
    assert run(rc(attribute="check item", value="lights", list_item=True), [first]).action == Action.CONFIRMED


def test_a_single_value_still_changes_when_the_claim_is_no_list_item():
    first = fact("17:30").model_copy(update={"origin_source": "DOC-OLD"})
    assert run(rc(value="17:00", change_type="changes", list_item=False), [first]).action == Action.SUPERSEDED


def test_two_statements_of_one_source_never_contradict_each_other_without_governance():
    stated = fact("20:00").model_copy(update={"origin_source": "DOC-X"})
    d = run(rc(value="18:00", change_type="states"), [stated], verdict=NOPOLICY, source=document())
    assert d.action == Action.ADDED and d.closes == [] and d.facts[0].status == FactStatus.VALID
    other = run(rc(value="18:00", change_type="states"), [stated.model_copy(update={"origin_source": "DOC-Y"})],
                verdict=NOPOLICY, source=document())
    assert other.action == Action.DISPUTED


def test_a_narrower_scope_stated_in_the_same_source_is_added_as_an_exception_even_without_governance():
    rule = fact("15:00").model_copy(update={"origin_source": "DOC-X"})
    d = run(rc(loc="ent:location:hamburg", value="12:00", rule_class="location exception"), [rule], verdict=NOPOLICY,
            source=document())
    assert d.action == Action.ADDED and [(link.rel, link.to_id) for link in d.links] == [(Rel.EXCEPTION_TO, rule.id)]


def test_a_rule_without_a_day_takes_the_day_another_claim_of_the_source_names_for_it():
    from kg.ingest.dates import share_start_days
    src = interview()
    named = gated(statement="Decision LOG-2026-009 sets the freeze to 17:00 from 4 May", attribute="freeze time",
                  value="17:00", proposed_valid_from="2026-05-04", decision_refs=["LOG-2026-009"], change_type="changes")
    bare = gated(statement="The plan is frozen at 17:00.", attribute="freeze_time", value="17:00")
    other = gated(statement="Tours leave at 17:00.", attribute="departure", value="17:00")
    out = share_start_days([named, bare, other], src)
    assert out[1].proposed_valid_from == "2026-05-04" and out[1].decision_refs == ["LOG-2026-009"]
    assert out[2].proposed_valid_from is None and out[0] is named
    now = gated(statement="After the freeze starts now at 17:00", attribute="freeze time", value="17:00",
                proposed_valid_from="2026-04-21", decision_refs=["LOG-2026-009"], change_type="changes")
    assert share_start_days([named, now], src)[1].proposed_valid_from == "2026-05-04"  # "now" is the day of the source
    past = gated(statement="Frozen at 17:00 since 1 April", attribute="freeze time", value="17:00",
                 proposed_valid_from="2026-04-01")
    assert share_start_days([past, bare], src)[1].proposed_valid_from is None  # a day before the source names no decision


def test_a_speaker_at_one_site_repeating_the_company_rule_confirms_it_whatever_class_the_model_gave():
    """Problem 3: a driver in one site says the company-wide value; the model scopes it to the site and calls it a
    location exception. Saying the value that already applies there changes nothing, so it is a confirmation."""
    rule = fact("10 minutes", value_type="duration", attribute="arrival lead time")
    claim = rc(loc="ent:location:berlin", value="10 minutes", value_type="duration", attribute="arrival lead time",
               rule_class="location exception", speaker_role="Truck Driver")
    d = run(claim, [rule], verdict=REFUSED)
    assert d.action == Action.CONFIRMED and d.confirms.id == rule.id and d.facts == [] and d.links == []


def test_a_speaker_at_one_site_saying_another_value_still_disputes_the_rule():
    rule = fact("10 minutes", value_type="duration", attribute="arrival lead time")
    claim = rc(loc="ent:location:berlin", value="15 minutes", value_type="duration", attribute="arrival lead time",
               rule_class="location exception", speaker_role="Truck Driver")
    d = run(claim, [rule], verdict=REFUSED)
    assert d.action == Action.DISPUTED and [(link.rel, link.to_id) for link in d.links] == [(Rel.CONFLICTS_WITH, rule.id)]


def test_a_site_with_its_own_exception_disputes_a_speaker_who_gives_the_company_value_there():
    company, hamburg = fact("15:00"), fact("12:00", key="ent:location:hh")
    d = run(rc(loc="ent:location:hh", value="15:00", rule_class="location exception"), [company, hamburg],
            verdict=REFUSED)
    assert d.action == Action.DISPUTED and d.against.id == hamburg.id
