"""The ingest report: what one source did to the graph, in the seven outcomes, plus what was dropped
and any warnings. Every entry names the thing, the property and the values, so a reader sees what changed without
looking up ids; `summary` puts the real changes first."""

from collections.abc import Callable

from pydantic import BaseModel, Field

from kg.graph.models import Fact
from kg.graph.vocabulary import Node, Rel
from kg.ingest.affected import Affected
from kg.ingest.decide import Action, Decision
from kg.ingest.schemas import DroppedStatement

NameOf = Callable[[str], str]


class Point(BaseModel):
    """What a fact is about: the thing, its property and where it applies."""

    subject: str = ""
    attribute: str = ""
    scope: str = ""


class Added(Point):
    fact_id: str
    statement: str
    value: str = ""
    kind: str
    status: str = ""
    valid_from: str | None = None


class Confirmed(Point):
    fact_id: str
    statement: str  # the fact that was confirmed
    value: str = ""
    said: str = ""  # how this source put it


class Superseded(Point):
    old_fact_id: str
    new_fact_id: str
    old_value: str = ""
    new_value: str = ""
    old_statement: str = ""
    new_statement: str = ""
    valid_from: str | None
    old_valid_to: str | None = None
    decided_by: str | None = None
    based_on: list[str] = Field(default_factory=list)


class Disputed(Point):
    fact_id: str
    claim: str
    value: str = ""
    reason: str
    stated_by: str | None
    conflicts_with: str | None
    conflicting_value: str | None = None
    conflicting_statement: str | None = None


class Pending(Point):
    fact_id: str
    statement: str
    value: str = ""
    needs_approval_from: str | None
    would_replace: str | None = None  # the value now in force, if the proposal is approved


class Ended(Point):
    fact_id: str
    value: str = ""
    statement: str = ""
    valid_to: str
    ended_by: str | None = None


class AffectedItem(BaseModel):
    fact_id: str | None  # None when the affected thing is a step, role or location
    entity_id: str | None
    name: str
    because_of: str


class AudienceEntry(BaseModel):
    """One `visible_to` name and what it resolved to."""

    name: str
    entity: str | None  # None: the name matches no role or group
    matched_by: str  # exact | alias | normalised | meaning | introduced | unresolved


class Audience(BaseModel):
    entries: list[AudienceEntry] = Field(default_factory=list)
    readable_by: list[str] = Field(default_factory=list)  # known roles that may read the source


class IngestReport(BaseModel):
    source_id: str
    outcome: str = "ingested"  # or "unchanged", "duplicate", "metadata_updated"
    duplicate_of: str | None = None
    summary: list[str] = Field(default_factory=list)  # one line per real change, read this first
    counts: dict[str, int] = Field(default_factory=dict)
    added: list[Added] = Field(default_factory=list)
    confirmed: list[Confirmed] = Field(default_factory=list)
    superseded: list[Superseded] = Field(default_factory=list)
    disputed: list[Disputed] = Field(default_factory=list)
    pending: list[Pending] = Field(default_factory=list)
    ended: list[Ended] = Field(default_factory=list)
    affected: list[AffectedItem] = Field(default_factory=list)
    dropped: list[DroppedStatement] = Field(default_factory=list)
    audience: Audience | None = None
    version: dict | None = None  # how this upload relates to an earlier one of the same source
    coverage: dict | None = None  # sentences of the source accounted for by a claim or a drop
    warnings: list[str] = Field(default_factory=list)


def _iso(d) -> str | None:
    return d.isoformat() if d else None


def _stated_by(f: Fact) -> str | None:
    return " · ".join(x for x in (f.stated_by_person, f.stated_by_role) if x) or None


def _point(f: Fact, name_of: NameOf) -> dict:
    return dict(subject=name_of(f.subject_id) if f.subject_id else "", attribute=f.attribute, scope=f.scope)


def _label(p: Point) -> str:
    where = f" ({p.scope})" if p.scope and p.scope != "company-wide" else ""
    return f"{p.subject} · {p.attribute}{where}"


def _summary(r: IngestReport) -> list[str]:
    lines = [f"Changed: {_label(s)}: {s.old_value} -> {s.new_value}"
             + (f" from {s.valid_from}" if s.valid_from else "")
             + (f" ({', '.join(s.based_on)})" if s.based_on else "") for s in r.superseded]
    lines += [f"Ended: {_label(e)}: {e.value} (valid until {e.valid_to})" for e in r.ended]
    lines += [f"Disputed: {_label(d)}: {d.stated_by or 'the speaker'} says {d.value}"
              + (f", the rule says {d.conflicting_value}" if d.conflicting_value else "") for d in r.disputed]
    lines += [f"Pending: {_label(p)}: {p.value}" + (f" instead of {p.would_replace}" if p.would_replace else "")
              + (f", needs approval from {p.needs_approval_from}" if p.needs_approval_from else "") for p in r.pending]
    lines += [f"Added: {len(r.added)} new facts" if r.added else "", f"Confirmed: {len(r.confirmed)} facts" if r.confirmed else ""]
    return [line for line in lines if line]


def build_report(source_id: str, decisions: list[Decision], affected: list[Affected],
                 dropped: list[DroppedStatement], warnings: list[str], name_of: NameOf | None = None,
                 fact_of: Callable[[str], Fact | None] | None = None) -> IngestReport:
    """`name_of` turns an entity id into its name; `fact_of` reads a stored fact (for what a dispute or a proposal
    is set against). Both default to showing the id only."""
    name_of = name_of or (lambda i: i)
    fact_of = fact_of or (lambda _i: None)
    report = IngestReport(source_id=source_id, dropped=dropped, warnings=list(warnings))
    for d in decisions:
        f = d.fact  # None for a removal: it only closes facts
        who = d.rc.claim.speaker_role
        match d.action:
            case Action.ADDED:
                report.added.append(Added(**_point(f, name_of), fact_id=f.id, statement=f.statement, value=f.value,
                                          kind=f.kind, status=str(f.status), valid_from=_iso(f.valid_from)))
            case Action.CONFIRMED:
                report.confirmed.append(Confirmed(**_point(f, name_of), fact_id=f.id, statement=f.statement,
                                                  value=f.value, said=d.rc.claim.statement))
            case Action.SUPERSEDED:
                new = {x.id: x for x in d.facts}
                old = {c.fact_id: c for c in d.closes}
                for link in d.links:
                    if link.rel != Rel.REPLACES:
                        continue
                    n, c = new.get(link.from_id), old.get(link.to_id)
                    o = c.old if c else None
                    ref = n or o
                    report.superseded.append(Superseded(
                        **(_point(ref, name_of) if ref else {}), old_fact_id=link.to_id, new_fact_id=link.from_id,
                        old_value=o.value if o else "", new_value=n.value if n else "",
                        old_statement=o.statement if o else "", new_statement=n.statement if n else "",
                        valid_from=_iso(n.valid_from if n else None), old_valid_to=_iso(c.valid_to if c else None),
                        decided_by=who, based_on=list(d.based_on)))
            case Action.DISPUTED:
                other = next((link.to_id for link in d.links if link.rel == Rel.CONFLICTS_WITH), None)
                o = d.against or (fact_of(other) if other else None)
                report.disputed.append(Disputed(**_point(f, name_of), fact_id=f.id, claim=f.statement, value=f.value,
                                                reason=f.authority, stated_by=_stated_by(f), conflicts_with=other,
                                                conflicting_value=o.value if o else None,
                                                conflicting_statement=o.statement if o else None))
            case Action.PENDING:
                o = d.against
                report.pending.append(Pending(**_point(f, name_of), fact_id=f.id, statement=f.statement, value=f.value,
                                              needs_approval_from=f.approval_required_from,
                                              would_replace=o.value if o else None))
            case Action.ENDED:
                if not d.closes:
                    report.warnings.append(f"nothing found to end: {d.rc.claim.statement}")
                for c in d.closes:
                    o = c.old
                    report.ended.append(Ended(**(_point(o, name_of) if o else {}), fact_id=c.fact_id,
                                              value=o.value if o else "", statement=o.statement if o else "",
                                              valid_to=c.valid_to.isoformat(), ended_by=who))
    report.affected = [AffectedItem(fact_id=a.id if a.node == Node.FACT else None,
                                    entity_id=a.id if a.node == Node.ENTITY else None,
                                    name=a.label, because_of=a.because_of) for a in affected]
    report.counts = {k: len(getattr(report, k)) for k in
                     ("added", "confirmed", "superseded", "disputed", "pending", "ended", "affected", "dropped")}
    report.summary = _summary(report)
    return report
