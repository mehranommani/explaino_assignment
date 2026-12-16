"""The authority rules, stored as data. Governance claims become facts about a kind of rule.
`Policy.check` answers "may this role do this to this kind of rule on this date?" from the facts that held on that
date. The code names no role, person or principle. Only the words for attributes, ways of changing and types of
change are fixed."""

import re
from dataclasses import dataclass
from datetime import date
from typing import Literal

from kg.graph.ids import fact_id
from kg.graph.models import Entity, Fact, Source
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import FactStatus, Kind
from kg.ingest.names import (
    attribute_tokens,
    kind_slug,
    name_key,
    normalise_attribute,
    split_role,
)
from kg.ingest.resolve import Resolver
from kg.ingest.resolve_source import ResolvedClaim

GOVERNANCE = "governance policy"
# A step or detail of a documented process has no governance of its own: it is a company-wide rule.
# (Statements the model files under it, such as "nobody may change it", are misplaced and never read.)
INHERITS = {"process document content": "company-wide rule"}
CHANGED_BY = "may be changed by"
PROPOSED_BY = "may be proposed by"
APPROVED_BY = "approved by"
CHANGED_VIA = "changed via"
OWN_LOCATION = "limited to own location"
ATTRIBUTES = (CHANGED_BY, PROPOSED_BY, APPROVED_BY, CHANGED_VIA, OWN_LOCATION)
VIA = ("decision note", "explicit statement", "approved document version", "change request")
_YES = {"yes", "true", "1"}
_DECISION_NOTE = re.compile(r"^LOG-\d{4}-\d+", re.IGNORECASE)
_CHANGE_REQUEST = re.compile(r"^CR-\d{4}-\d+", re.IGNORECASE)

Result = Literal["allowed", "needs_approval", "not_allowed", "no_policy"]


@dataclass(frozen=True)
class Verdict:
    result: Result
    reason: str
    principle: str | None = None
    approver: str | None = None  # who must approve (needs_approval), or who will (a proposal)


def policy_attribute(attribute: str) -> str | None:
    """The policy attribute an extracted attribute means, or None."""
    tokens = attribute_tokens(attribute)
    return next((a for a in ATTRIBUTES if attribute_tokens(a) == tokens), None)


def reference_kind(ref: str) -> Kind | None:
    """What a decision reference names: a decision note or a change request."""
    if _DECISION_NOTE.match(ref.strip()):
        return Kind.DECISION_NOTE
    return Kind.CHANGE_REQUEST if _CHANGE_REQUEST.match(ref.strip()) else None


def via_of(source: Source, decision_refs: list[str]) -> str:
    """How a change reaches the graph, from what the source and the claim show."""
    kinds = {reference_kind(r) for r in decision_refs}
    if Kind.DECISION_NOTE in kinds:
        return "decision note"
    if Kind.CHANGE_REQUEST in kinds:
        return "change request"
    if (source.status or "").casefold() == "approved":
        return "approved document version"
    return "explicit statement"


def valid_value(attribute: str, value: str) -> bool:
    """A policy value is a role or department, one of the known ways, or yes/no; never prose."""
    v = normalise_attribute(value)
    if attribute == CHANGED_VIA:
        return v in {normalise_attribute(w) for w in VIA}
    if attribute == OWN_LOCATION:
        return v in _YES | {"no", "false", "0"}
    return bool(v) and v not in {normalise_attribute(w) for w in VIA} and "(" not in value and len(value) <= 60


def way_in(value: str) -> str | None:
    """The one way of changing (of the fixed four) whose words all occur in the value, when the model wrote the way in
    its own words and left `change_way` empty: "a new approved version of a process document" is "approved document
    version". None if no way or more than one fits."""
    words = attribute_tokens(value)
    fits = [w for w in VIA if attribute_tokens(w) <= words]
    return fits[0] if len(fits) == 1 else None


def about_rule_class(rc: ResolvedClaim) -> bool:
    return kind_slug(rc.claim.subject_kind) == Kind.RULE_CLASS


def policy_point(rc: ResolvedClaim) -> tuple[str, str] | None:
    """(policy attribute, value) of a governance claim about a kind of rule, else None. A way of changing comes from
    the fixed list the model chose from (`change_way`), never from free wording. Whether a role-like value is really a
    way is settled against the graph in `policy_facts`."""
    c = rc.claim
    attribute = policy_attribute(rc.attribute)
    if c.rule_class != GOVERNANCE or attribute is None or not about_rule_class(rc):
        return None
    if attribute == CHANGED_VIA or (attribute != OWN_LOCATION and not valid_value(attribute, c.value)
                                    and (c.change_way or way_in(c.value))):
        way = c.change_way or way_in(c.value)
        return (CHANGED_VIA, way) if way else None
    return (attribute, c.value) if valid_value(attribute, c.value) else None


def is_policy_claim(rc: ResolvedClaim) -> str | None:
    """The policy attribute of a governance claim about a kind of rule, else None."""
    point = policy_point(rc)
    return point[0] if point else None


def policy_fact(rc: ResolvedClaim, source: Source, today: date,
                point: tuple[str, str] | None = None) -> Fact | None:
    """The fact a governance claim stands for, or None if the claim is not governance. `point` overrides the
    (attribute, value) read from the claim, once roles are looked up."""
    c = rc.claim
    point = point or policy_point(rc)
    if point is None:
        return None
    attribute, value = point
    start = source.effective_from or source.date
    return Fact(
        id=fact_id(rc.subject_id, attribute, rc.scope_key, value, "rule"), kind="rule", statement=c.statement,
        attribute=attribute, value=" ".join(value.split()), subject_id=rc.subject_id, origin_source=source.id,
        scope=rc.scope, scope_key=rc.scope_key, status=FactStatus.VALID,
        valid_from=start, valid_from_precision="day" if start else "unknown",
        recorded_on=today, stated_by_person=c.speaker_person, stated_by_role=c.speaker_role,
        authority=f"governance stated in {source.id}", authority_rule=c.principle.strip() or None,
        confidence=c.confidence, visible_to=list(source.visible_to))


def least_privilege(items: list[tuple[str, str, str]]) -> set[tuple[str, str, str]]:
    """The (subject id, attribute, value) triples to drop. If one source lists a role both as allowed to propose and
    as allowed to change the same kind of rule, the role keeps only the weaker right: a wrong grant costs more than a
    missed one."""
    proposing = {(s, normalise_attribute(v)) for s, a, v in items if a == PROPOSED_BY}
    return {(s, a, v) for s, a, v in items if a == CHANGED_BY and (s, normalise_attribute(v)) in proposing}


GOVERNANCE_VIA = ("approved document version", "decision note")


def states_governance(source: Source, rc: ResolvedClaim) -> bool:
    """Governance is written in approved documents and decision notes. A remark in an interview ("a local habit, a
    meeting or an e-mail changes nothing") is too easily read as a grant, so it is never taken as policy."""
    return via_of(source, rc.claim.decision_refs) in GOVERNANCE_VIA


@dataclass
class PolicyFacts:
    facts: list[tuple[ResolvedClaim, Fact]]  # one fact per (kind of rule, attribute, value), with a claim stating it
    used: set[int]  # ids of every claim that is read as policy, also when another claim gave the same fact
    refused: dict[int, str]  # claim id -> why its right is not granted


def policy_facts(resolver: Resolver, claims: list[ResolvedClaim], source: Source,
                 today: date, warnings: list[str] | None = None) -> PolicyFacts:
    """The policy facts of a source's governance claims (written by the writer, not here). Roles named as values are
    looked up, so "Head of Logistics" is one role however it is written; nothing is created. A name that is no known
    role or group is kept as written (it grants nothing until such a role exists) and reported in `warnings`."""
    pending: dict[tuple[str, str, str], ResolvedClaim] = {}  # (subject id, attribute, value): one fact each
    said: dict[tuple[str, str, str], list[ResolvedClaim]] = {}
    for rc in claims:
        point = policy_point(rc)
        if point is None or not states_governance(source, rc):
            continue
        for attribute, value in _points(resolver, rc, *point, warnings):
            pending.setdefault((rc.subject_id, attribute, value), rc)
            said.setdefault((rc.subject_id, attribute, value), []).append(rc)
    dropped = least_privilege(list(pending))
    refused = {id(rc): f"the same source lists {value} as proposer too: only the right to propose is kept"
               for key in dropped for rc in said[key] for value in [key[2]]}
    used = {id(rc) for key, rcs in said.items() if key not in dropped for rc in rcs}
    return PolicyFacts([(rc, policy_fact(rc, source, today, (attribute, value)))
                        for (subject, attribute, value), rc in pending.items() if (subject, attribute, value) not in dropped],
                       used, {k: v for k, v in refused.items() if k not in used})


def _points(resolver: Resolver, rc: ResolvedClaim, attribute: str, value: str,
            warnings: list[str] | None) -> list[tuple[str, str]]:
    """What one governance claim says. "The Head changes it through a decision note" says who and how: a role (looked
    up, never created) and, for a right to change or approve, the way. A way written where a role belongs ("may be
    changed by a new approved document version") is only a way."""
    way = rc.claim.change_way or way_in(value)
    if attribute not in (CHANGED_BY, PROPOSED_BY, APPROVED_BY):
        return [(attribute, value)]
    ways = [(CHANGED_VIA, way)] if way and attribute != PROPOSED_BY else []
    if normalise_attribute(value).startswith("nobody"):
        return [(attribute, "nobody")]
    if found := resolver.find_audience(value):
        return [(attribute, found.name), *ways]
    if way:
        return ways or [(CHANGED_VIA, way)]
    name = split_role(value)[0]
    if warnings is not None:
        warnings.append(f"governance names '{name}' ({rc.attribute} {rc.claim.subject_name}), which is no known role "
                        "or group: nobody holds this right until such a role exists")
    return [(attribute, name)]


class Policy:
    def __init__(self, repo: GraphRepository):
        self.repo = repo

    def _rule_class(self, name: str) -> Entity | None:
        return next((e for e in self.repo.find_entities_by_key(name_key(name)) if kind_slug(e.kind) == Kind.RULE_CLASS), None)

    def _policy(self, rule_class: str, on_date: date) -> dict[str, list[Fact]]:
        cls = self._rule_class(rule_class) if rule_class else None
        by_attr: dict[str, list[Fact]] = {}
        for f in self.repo.facts_about(cls.id, on_date) if cls else []:
            if (a := policy_attribute(f.attribute)):
                by_attr.setdefault(a, []).append(f)
        return by_attr

    def _matches(self, role_id: str, value: str) -> bool:
        """The role is the one named, or belongs to the group named ("all employees")."""
        named = {e.id for e in self.repo.find_entities_by_key(name_key(value)) if kind_slug(e.kind) in (Kind.ROLE, Kind.GROUP)}
        return role_id in named or bool(named & set(self.repo.group_ids_of(role_id)))

    def check(self, role_id: str, rule_class: str, change_type: str, on_date: date, via: str | None = None,
              claim_location_id: str | None = None, speaker_location_id: str | None = None) -> Verdict:
        if change_type == "confirms_unchanged":
            return Verdict("allowed", "a confirmation changes nothing")
        by_attr = self._policy(INHERITS.get(rule_class, rule_class), on_date)
        # A line such as "limited to own location" names nobody: until governance says who decides, it is no policy.
        if not any(a in by_attr for a in (CHANGED_BY, APPROVED_BY, PROPOSED_BY)):
            return Verdict("no_policy", f"no governance known for '{rule_class}' on {on_date}")
        role = self.repo.get_entity(role_id)
        who = role.name if role else role_id
        local_only = any(normalise_attribute(f.value) in _YES for f in by_attr.get(OWN_LOCATION, []))
        at_location = bool(claim_location_id) and claim_location_id == speaker_location_id

        def holder(attr: str, needs_location: bool = False) -> Fact | None:
            if needs_location and local_only and not at_location:
                return None
            return next((f for f in by_attr.get(attr, []) if self._matches(role_id, f.value)), None)

        def names(attr: str) -> str:
            found = [v for v in dict.fromkeys(f.value for f in by_attr.get(attr, [])) if v != "nobody"]
            return ", ".join(found) or "nobody"

        approver = next(iter(by_attr.get(APPROVED_BY, [])), None)
        principle_changing = next(iter(by_attr.get(CHANGED_BY, [])), None)

        if change_type == "approves":
            f = holder(APPROVED_BY)
            return (Verdict("allowed", f"{who} approves {rule_class}", f.authority_rule) if f else
                    Verdict("not_allowed", f"only {names(APPROVED_BY)} approves {rule_class}",
                            approver.authority_rule if approver else None))
        if change_type == "proposes":
            f = holder(CHANGED_BY, True) or holder(PROPOSED_BY, True)
            if f:
                return Verdict("allowed", f"{who} may propose a change to {rule_class}", f.authority_rule,
                               approver.value if approver else None)
            if via == "change request" and approver:  # anybody may file one (G5); the approver decides
                return Verdict("allowed", f"{who} files a change request; {approver.value} decides",
                               approver.authority_rule, approver.value)
            first = next(iter(by_attr.get(PROPOSED_BY, [])), None)
            return Verdict("not_allowed", f"{who} may not propose a change to {rule_class}; allowed: {names(PROPOSED_BY)}",
                           first.authority_rule if first else None)
        f = holder(CHANGED_BY, True)
        approves = None if f else holder(APPROVED_BY)  # who approves a kind of rule may also state it
        if f or approves:
            f = f or approves
            ways = {normalise_attribute(w.value) for w in by_attr.get(CHANGED_VIA, [])}
            own_document = bool(approves) and via == "approved document version"
            if via and ways and normalise_attribute(via) not in ways and not own_document:
                return Verdict("not_allowed", f"{rule_class} is changed via {names(CHANGED_VIA)}, not via {via}",
                               f.authority_rule)
            return Verdict("allowed", f"{who} may change {rule_class}", f.authority_rule)
        # Where nobody owns a rule alone, a proposer's statement is recorded as a proposal. Where an
        # owner exists, others' statements are descriptions; they propose with a change request.
        f = holder(PROPOSED_BY, True)
        if f and approver and not by_attr.get(CHANGED_BY):
            return Verdict("needs_approval", f"{who} may only propose; {approver.value} must approve",
                           f.authority_rule, approver.value)
        return Verdict("not_allowed", f"{who} may not change {rule_class}; allowed: {names(CHANGED_BY)}",
                       principle_changing.authority_rule if principle_changing else None)
