"""Decides what happens to each claim: add it, confirm it, replace an old value, mark it disputed,
keep it pending, or end a value, and why. It only reads the facts it is given and the authority check, and returns
a decision. It writes nothing and never calls the model. The writer applies the decisions."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from itertools import count

from kg.graph.ids import COMPANY_WIDE, fact_id, normalise_value
from kg.graph.models import Fact, Source
from kg.graph.vocabulary import FactStatus, Rel
from kg.ingest.dates import Dates, day_before, resolve_dates
from kg.ingest.policy import Verdict, via_of
from kg.ingest.resolve_source import ResolvedClaim

Authority = Callable[..., Verdict]  # (role_id, rule_class, change_type, on_date, via=, claim_location_id=, speaker_location_id=)


class Action(StrEnum):
    ADDED = "added"
    CONFIRMED = "confirmed"
    SUPERSEDED = "superseded"
    DISPUTED = "disputed"
    PENDING = "pending"
    ENDED = "ended"


@dataclass(frozen=True)
class Closing:
    """An existing fact whose validity ends."""

    fact_id: str
    valid_to: date
    status: FactStatus
    old: Fact | None = field(default=None, compare=False)  # the fact as it was, for the report


@dataclass(frozen=True)
class Link:
    from_id: str
    rel: Rel
    to_id: str


@dataclass
class Decision:
    action: Action
    rc: ResolvedClaim
    reason: str
    facts: list[Fact] = field(default_factory=list)  # new or updated facts to write
    confirms: Fact | None = None  # existing fact that gains this source (its dates may move earlier)
    closes: list[Closing] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    based_on: list[str] = field(default_factory=list)  # decision / change request refs
    verdict: Verdict | None = None
    against: Fact | None = None  # the fact in force that a dispute or a proposal is set against

    @property
    def fact(self) -> Fact | None:
        return self.facts[0] if self.facts else (self.confirms)


def _parts(key: str) -> set[str]:
    return set(key.split("|")) - {COMPANY_WIDE}


def _same_value(f: Fact, rc: ResolvedClaim) -> bool:
    c = rc.claim
    return f.id in rc.same_as or normalise_value(f.value, f.value_type) == normalise_value(c.value, c.value_type)


def _valid_rules(facts: Sequence[Fact], beside: frozenset[str] = frozenset()) -> list[Fact]:
    """`beside`: facts the claim can hold next to, which it neither changes nor contradicts."""
    return [f for f in facts if f.kind == "rule" and f.status == FactStatus.VALID and f.id not in beside]


class _Ctx:
    def __init__(self, rc: ResolvedClaim, source: Source, today: date, dates: Dates, via: str, verdict: Verdict,
                 existing: Sequence[Fact] = (), stated: set[str] | None = None):
        self.rc, self.c, self.source, self.today = rc, rc.claim, source, today
        self.stated = stated  # None: first upload of the source; else the facts this upload states
        self.stored = {f.id: f for f in existing}
        self.dates, self.via, self.verdict = dates, via, verdict
        self.who = rc.claim.speaker_role or "the speaker"
        self.boundary = dates.valid_from or source.date or today  # the day the new state starts

    def said_now(self, f: Fact) -> bool:
        """The fact comes from this upload of the source. An older upload of the same id is not "this source": a
        new version of a document replaces what the old one said."""
        return f.origin_source == self.source.id and (self.stated is None or f.id in self.stated)

    def fact(self, kind: str, status: FactStatus, authority: str, **extra) -> Fact:
        rc, c, d = self.rc, self.c, self.dates
        return Fact(
            id=self.new_id(kind, status), kind=kind,
            statement=c.statement, attribute=rc.attribute, value=" ".join(c.value.split()),
            value_type=c.value_type, subject_id=rc.subject_id, origin_source=self.source.id, scope=rc.scope, scope_key=rc.scope_key,
            status=status, valid_from=d.valid_from, valid_from_precision=d.precision, valid_from_phrase=d.phrase,
            known_since=d.known_since, recorded_on=self.today, stated_by_person=c.speaker_person,
            stated_by_role=c.speaker_role, authority=authority, authority_rule=self.verdict.principle or None,
            confidence=c.confidence, visible_to=list(self.source.visible_to), **extra)

    def new_id(self, kind: str, status: FactStatus) -> str:
        """The id of the fact this claim stands for. A value that comes back after its earlier fact
        ended or was disputed is a new fact, so history is never overwritten."""
        rc, c = self.rc, self.c
        for revision in count(1):
            fid = fact_id(rc.subject_id, rc.attribute, rc.scope_key, c.value, kind, c.value_type, revision)
            if fid not in self.stored or self.stored[fid].status == status:
                return fid

    def why(self, text: str = "") -> str:
        v = self.verdict
        principle = f" ({v.principle})" if v.principle else ""
        return f"{text or v.reason}{principle}; via {self.via}; stated by {self.who} in {self.source.id}"

    def decision(self, action: Action, reason: str, **kw) -> Decision:
        return Decision(action, self.rc, reason, based_on=list(self.c.decision_refs), verdict=self.verdict, **kw)


def _confirm(x: _Ctx, f: Fact, note: str = "") -> Decision:
    d, update = x.dates, {}
    earlier = d.valid_from and (f.valid_from is None or (d.valid_from < f.valid_from
                                                          and (d.authoritative or f.valid_from_precision == "unknown")))
    if earlier:
        update = dict(valid_from=d.valid_from, valid_from_precision=d.precision, valid_from_phrase=d.phrase, known_since=None)
    elif f.valid_from is None and d.known_since and (f.known_since is None or d.known_since < f.known_since):
        update = dict(known_since=d.known_since)
    return x.decision(Action.CONFIRMED, note or f"same value as the fact already in the graph; {x.source.id} added as a source",
                      confirms=f.model_copy(update=update))


def _pending(x: _Ctx, target: Fact | None, exception: bool) -> Decision:
    v = x.verdict
    refs = x.c.decision_refs
    f = x.fact("rule", FactStatus.PROPOSED, x.why(f"proposal; {v.approver or 'an approver'} must approve it; has no effect until then"),
               approval_required_from=v.approver, approval_state="pending", approval_ref=refs[0] if refs else None)
    links = [Link(f.id, Rel.EXCEPTION_TO, target.id)] if target and exception else []
    return x.decision(Action.PENDING, f.authority, facts=[f], links=links, against=target)


def _disputed(x: _Ctx, target: Fact | None) -> Decision:
    v = x.verdict
    f = x.fact("rule", FactStatus.DISPUTED, x.why(f"{x.who} has no authority to decide this ({v.reason}); the valid rule stays"))
    links = [Link(f.id, Rel.CONFLICTS_WITH, target.id)] if target else []
    return x.decision(Action.DISPUTED, f.authority, facts=[f], links=links, against=target)


def _change(x: _Ctx, target: Fact, exception: bool) -> Decision:
    v = x.verdict
    if x.c.change_type == "proposes":
        return _pending(x, target, exception) if v.result in ("allowed", "needs_approval") else _disputed(x, target)
    if v.result == "needs_approval":
        return _pending(x, target, exception)
    if v.result != "allowed":  # not allowed, or no governance known: a change is never accepted unverified
        return _disputed(x, target)
    if exception:
        f = x.fact("rule", FactStatus.VALID, x.why())
        return x.decision(Action.ADDED, f.authority, facts=[f], links=[Link(f.id, Rel.EXCEPTION_TO, target.id)])
    f = x.fact("rule", FactStatus.VALID, x.why())
    return x.decision(Action.SUPERSEDED, f.authority, facts=[f],
                      closes=[Closing(target.id, max(day_before(x.boundary), target.valid_from or day_before(x.boundary)),
                                      FactStatus.SUPERSEDED, target)],
                      links=[Link(f.id, Rel.REPLACES, target.id)])


def _new(x: _Ctx) -> Decision:
    v = x.verdict
    if x.c.change_type == "proposes" and v.result in ("allowed", "needs_approval") or v.result == "needs_approval":
        return _pending(x, None, False)
    if v.result == "no_policy":
        f = x.fact("rule", FactStatus.VALID, x.why("no governance known yet; accepted as new knowledge"))
        return x.decision(Action.ADDED, f.authority, facts=[f])
    if v.result == "allowed":
        f = x.fact("rule", FactStatus.VALID, x.why())
        return x.decision(Action.ADDED, f.authority, facts=[f])
    return _practice_fact(x, None)  # presented as the rule but nobody with authority said it


def _beside(x: _Ctx, wider: Fact | None) -> Decision:
    """New knowledge next to an existing fact. A narrower scope than the wider fact is its exception."""
    d = _new(x)
    if wider and d.action == Action.ADDED and d.facts and not x.c.list_item:
        d.links.append(Link(d.facts[0].id, Rel.EXCEPTION_TO, wider.id))
    return d


def _practice_fact(x: _Ctx, rule: Fact | None) -> Decision:
    f = x.fact("practice", FactStatus.VALID,
               x.why(f"practice described by {x.who}; not an approved rule"))
    links = [Link(f.id, Rel.DEVIATES_FROM, rule.id)] if rule and not _same_value(rule, x.rc) else []
    return x.decision(Action.ADDED, f.authority, facts=[f], links=links)


def _rule(x: _Ctx, point: list[Fact]) -> Decision:
    rules = _valid_rules(point, x.rc.compatible_with)
    key = x.rc.scope_key
    here = [f for f in rules if f.scope_key == key]
    cur = next((f for f in here if _same_value(f, x.rc)), here[0] if here else None)
    wider = sorted((f for f in rules if _parts(f.scope_key) < _parts(key)), key=lambda f: len(_parts(f.scope_key)))
    base = None if cur else (wider[-1] if wider else None)
    if cur and _same_value(cur, x.rc):
        return _confirm(x, cur)
    if base and _same_value(base, x.rc):  # the value that applies there already: a repeat, whatever class it got
        return _confirm(x, base, f"restates the rule that applies everywhere ({base.scope}); {x.source.id} added as a source")
    target = cur or base
    if target and (x.c.list_item or x.said_now(target)):
        return _beside(x, base)  # another item of a list, or one source stating both: nothing is changed
    return _change(x, target, exception=cur is None) if target else _new(x)


def _practice(x: _Ctx, point: list[Fact]) -> Decision:
    rules = _valid_rules(point, x.rc.compatible_with)
    key = x.rc.scope_key
    same = [f for f in rules if f.scope_key == key]
    wider = sorted((f for f in rules if _parts(f.scope_key) < _parts(key)), key=lambda f: len(_parts(f.scope_key)))
    rule = same[0] if same else (wider[-1] if wider else None)
    if rule and _same_value(rule, x.rc):
        return _confirm(x, rule, f"the practice agrees with the rule; {x.source.id} added as a source")
    return _practice_fact(x, rule)


def _end(x: _Ctx, existing: list[Fact]) -> Decision | None:
    """Ends what the claim names. In order: the fact with that value; else the facts of that attribute; else (a
    removal that names no attribute we know) everything valid about the subject, practices as well as rules, because a
    decision that a meeting ends also ends the meeting people hold. It never ends what this same source just stated:
    "17:30 until 4 May" ends the old time, not the new one."""
    if x.verdict.result != "allowed":
        return None
    rc = x.rc
    about = [f for f in existing if f.status == FactStatus.VALID and f.subject_id == rc.subject_id
             and f.scope_key == rc.scope_key and not x.said_now(f)]
    named = [f for f in about if f.attribute == rc.attribute]
    known = any(f.attribute == rc.attribute and f.scope_key == rc.scope_key for f in existing)
    targets = [f for f in named if _same_value(f, rc)] or named or ([] if known else about)
    if not targets:
        return None
    valid_to = day_before(x.boundary)
    return x.decision(Action.ENDED, x.why("ended by someone who may decide this"),
                      closes=[Closing(f.id, max(valid_to, f.valid_from or valid_to), FactStatus.ENDED, f) for f in targets])


def _approve(x: _Ctx, existing: list[Fact], proposed: Sequence[Fact]) -> Decision | None:
    props = [p for p in proposed if p.status == FactStatus.PROPOSED and p.approval_ref in x.c.decision_refs]
    if not props:
        return None
    if x.verdict.result != "allowed":
        return _disputed(x, props[0])
    facts, closes, links = [], [], []
    for p in props:
        cur = next((f for f in _valid_rules(existing) if f.subject_id == p.subject_id and f.attribute == p.attribute
                    and f.scope_key == p.scope_key and f.id != p.id), None)
        facts.append(p.model_copy(update=dict(
            status=FactStatus.VALID, approval_state="approved", valid_from=x.dates.valid_from or x.boundary,
            valid_from_precision=x.dates.precision if x.dates.valid_from else "day", valid_from_phrase=x.dates.phrase,
            authority=x.why(f"approved by {x.who}; the proposal {p.approval_ref} is now valid"))))
        if cur:
            closes.append(Closing(cur.id, max(day_before(x.boundary), cur.valid_from or day_before(x.boundary)),
                                  FactStatus.SUPERSEDED, cur))
            links.append(Link(p.id, Rel.REPLACES, cur.id))
    return x.decision(Action.SUPERSEDED if closes else Action.ADDED, facts[0].authority, facts=facts, closes=closes, links=links)


def restated(claims: Sequence[ResolvedClaim], facts_of: Callable[[str], list[Fact]]) -> set[str]:
    """The facts an upload states again with the same value, whatever order its claims are decided in."""
    return {f.id for rc in claims for f in facts_of(rc.subject_id)
            if f.attribute == rc.attribute and f.scope_key == rc.scope_key and _same_value(f, rc)}


def decide(rc: ResolvedClaim, existing: list[Fact], authority: Authority, source: Source, today: date,
           proposed: Sequence[Fact] = (), stated: set[str] | None = None) -> Decision:
    """existing: the facts about the claim's subject. proposed: proposed facts whose approval_ref the claim names."""
    c = rc.claim
    dates = resolve_dates(c, source)
    on = dates.valid_from or source.date or today
    via = via_of(source, c.decision_refs)
    if rc.authority_role_id:
        verdict = authority(rc.authority_role_id, c.rule_class, c.change_type, on, via=via,
                            claim_location_id=rc.location_id, speaker_location_id=rc.speaker_location_id)
    else:
        verdict = Verdict("not_allowed", "the speaker's role is not known")
    x = _Ctx(rc, source, today, dates, via, verdict, existing, stated)
    out = _approve(x, existing, proposed) if c.change_type == "approves" else None
    if out is None and c.change_type == "ends":
        out = _end(x, existing) or (x.decision(Action.ENDED, "nothing valid to end") if x.verdict.result == "allowed" else None)
    if out is None:
        point = [f for f in existing if f.subject_id == rc.subject_id and f.attribute == rc.attribute]
        out = _practice(x, point) if c.kind == "practice" else _rule(x, point)
    again = next((f for f in existing if out.facts and f.id == out.facts[0].id and f.status == out.facts[0].status), None)
    if again and out.action in (Action.ADDED, Action.DISPUTED, Action.PENDING):
        return x.decision(Action.CONFIRMED, f"already in the graph; {source.id} added as a source", confirms=again)
    return out
