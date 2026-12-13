"""The authority policy as data (ADR 0003, data-model.md). Governance claims become facts on
`rule_class` entities; `Policy.check` answers "may this role do this to this kind of rule on
this date?" from the facts that held on that date. No role, person or principle name is in the
code: only the vocabulary of attributes, ways of changing and change types is fixed."""

import re
from dataclasses import dataclass
from datetime import date
from typing import Literal

from kg.graph.ids import fact_id
from kg.graph.models import Entity, Fact, Source
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import FactStatus, Kind, Node, Rel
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


def via_of(source: Source, decision_refs: list[str]) -> str:
    """How a change reaches the graph, from what the source and the claim show."""
    if any(_DECISION_NOTE.match(r.strip()) for r in decision_refs):
        return "decision note"
    if any(_CHANGE_REQUEST.match(r.strip()) for r in decision_refs):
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


def is_policy_claim(rc: ResolvedClaim) -> str | None:
    """The policy attribute of a governance claim about a kind of rule, else None."""
    c = rc.claim
    attribute = policy_attribute(rc.attribute)
    if (c.rule_class != GOVERNANCE or attribute is None or kind_slug(c.subject_kind) != Kind.RULE_CLASS
            or not valid_value(attribute, c.value)):
        return None
    return attribute


def policy_fact(rc: ResolvedClaim, source: Source, today: date, value: str | None = None) -> Fact | None:
    """The fact a governance claim stands for, or None if the claim is not governance."""
    c = rc.claim
    attribute = is_policy_claim(rc)
    if attribute is None:
        return None
    value = value or c.value
    start = source.effective_from or source.date
    return Fact(
        id=fact_id(rc.subject_id, attribute, rc.scope_key, value, "rule"), kind="rule", statement=c.statement,
        attribute=attribute, value=" ".join(value.split()), subject_id=rc.subject_id,
        scope=rc.scope, scope_key=rc.scope_key, status=FactStatus.VALID,
        valid_from=start, valid_from_precision="day" if start else "unknown",
        recorded_on=today, stated_by_person=c.speaker_person, stated_by_role=c.speaker_role,
        authority=f"governance stated in {source.id}", authority_rule=c.principle.strip() or None,
        confidence=c.confidence, visible_to=list(source.visible_to))


def least_privilege(items: list[tuple[str, str, str]]) -> set[tuple[str, str, str]]:
    """(subject id, attribute, value) triples to drop. A role that one source lists both as
    allowed to propose and as allowed to change the same kind of rule gets the weaker right:
    a wrong grant of authority costs more than a missed one."""
    proposing = {(s, normalise_attribute(v)) for s, a, v in items if a == PROPOSED_BY}
    return {(s, a, v) for s, a, v in items if a == CHANGED_BY and (s, normalise_attribute(v)) in proposing}


def store_policy(resolver: Resolver, claims: list[ResolvedClaim], source: Source, today: date) -> list[Fact]:
    """Write the governance claims of a source as policy facts (the general writer is KG-09).
    Roles named as values are resolved, so "Head of Logistics" is one role however it is written."""
    repo = resolver.repo
    pending: list[tuple[ResolvedClaim, str, str]] = []
    for rc in claims:
        attribute = is_policy_claim(rc)
        if attribute is None:
            continue
        value = rc.claim.value
        if attribute in (CHANGED_BY, PROPOSED_BY, APPROVED_BY):
            nobody = normalise_attribute(value).startswith("nobody")
            value = "nobody" if nobody else resolver.audience(split_role(value)[0], source).name
        pending.append((rc, attribute, value))
    dropped = least_privilege([(rc.subject_id, a, v) for rc, a, v in pending])
    written = []
    for rc, attribute, value in pending:
        if (rc.subject_id, attribute, value) in dropped:
            continue
        fact = policy_fact(rc, source, today, value)
        repo.upsert_fact(fact)
        repo.relate(Node.FACT, fact.id, Rel.ABOUT, Node.ENTITY, rc.subject_id)
        repo.relate(Node.FACT, fact.id, Rel.STATED_IN, Node.SOURCE, source.id, passage=rc.claim.passage,
                    stated_by_person=rc.claim.speaker_person, stated_by_role=rc.claim.speaker_role,
                    confidence=rc.claim.confidence, recorded_on=today)
        written.append(fact)
    return written


class Policy:
    def __init__(self, repo: GraphRepository):
        self.repo = repo

    def _rule_class(self, name: str) -> Entity | None:
        return next((e for e in self.repo.find_entities_by_key(name_key(name)) if kind_slug(e.kind) == Kind.RULE_CLASS), None)

    def _matches(self, role_id: str, value: str) -> bool:
        """The role is the one named, or belongs to the group named ("all employees")."""
        named = {e.id for e in self.repo.find_entities_by_key(name_key(value)) if kind_slug(e.kind) in (Kind.ROLE, Kind.GROUP)}
        return role_id in named or bool(named & set(self.repo.group_ids_of(role_id)))

    def check(self, role_id: str, rule_class: str, change_type: str, on_date: date, via: str | None = None,
              claim_location_id: str | None = None, speaker_location_id: str | None = None) -> Verdict:
        if change_type == "confirms_unchanged":
            return Verdict("allowed", "a confirmation changes nothing")
        cls = self._rule_class(rule_class)
        facts = self.repo.facts_about(cls.id, on_date) if cls else []
        by_attr: dict[str, list[Fact]] = {}
        for f in facts:
            if (a := policy_attribute(f.attribute)):
                by_attr.setdefault(a, []).append(f)
        if not by_attr:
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
            first = next(iter(by_attr.get(PROPOSED_BY, [])), None)
            return Verdict("not_allowed", f"{who} may not propose a change to {rule_class}; allowed: {names(PROPOSED_BY)}",
                           first.authority_rule if first else None)
        f = holder(CHANGED_BY, True)
        if f:
            ways = {normalise_attribute(w.value) for w in by_attr.get(CHANGED_VIA, [])}
            if via and ways and normalise_attribute(via) not in ways:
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
