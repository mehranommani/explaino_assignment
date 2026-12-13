"""The ingest report: what one source did to the graph, in the seven outcomes the assignment
names, plus what was dropped and any warnings."""

from pydantic import BaseModel, Field

from kg.graph.models import Fact
from kg.graph.vocabulary import Node, Rel
from kg.ingest.affected import Affected
from kg.ingest.decide import Action, Decision
from kg.ingest.schemas import DroppedStatement


class Added(BaseModel):
    fact_id: str
    statement: str
    scope: str
    kind: str


class Confirmed(BaseModel):
    fact_id: str
    statement: str


class Superseded(BaseModel):
    old_fact_id: str
    new_fact_id: str
    valid_from: str | None


class Disputed(BaseModel):
    fact_id: str
    claim: str
    reason: str
    stated_by: str | None
    conflicts_with: str | None


class Pending(BaseModel):
    fact_id: str
    statement: str
    needs_approval_from: str | None


class Ended(BaseModel):
    fact_id: str
    valid_to: str


class AffectedItem(BaseModel):
    fact_id: str | None  # None when the affected thing is a step, role or location
    entity_id: str | None
    name: str
    because_of: str


class IngestReport(BaseModel):
    source_id: str
    outcome: str = "ingested"  # or "unchanged": the same source was ingested before
    added: list[Added] = Field(default_factory=list)
    confirmed: list[Confirmed] = Field(default_factory=list)
    superseded: list[Superseded] = Field(default_factory=list)
    disputed: list[Disputed] = Field(default_factory=list)
    pending: list[Pending] = Field(default_factory=list)
    ended: list[Ended] = Field(default_factory=list)
    affected: list[AffectedItem] = Field(default_factory=list)
    dropped: list[DroppedStatement] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def _iso(d) -> str | None:
    return d.isoformat() if d else None


def _stated_by(f: Fact) -> str | None:
    return " · ".join(x for x in (f.stated_by_person, f.stated_by_role) if x) or None


def build_report(source_id: str, decisions: list[Decision], affected: list[Affected],
                 dropped: list[DroppedStatement], warnings: list[str]) -> IngestReport:
    report = IngestReport(source_id=source_id, dropped=dropped, warnings=warnings)
    for d in decisions:
        f = d.fact  # None for a removal: it only closes facts
        match d.action:
            case Action.ADDED:
                report.added.append(Added(fact_id=f.id, statement=f.statement, scope=f.scope, kind=f.kind))
            case Action.CONFIRMED:
                report.confirmed.append(Confirmed(fact_id=f.id, statement=f.statement))
            case Action.SUPERSEDED:
                starts = {x.id: x.valid_from for x in d.facts}
                report.superseded += [Superseded(old_fact_id=link.to_id, new_fact_id=link.from_id,
                                                 valid_from=_iso(starts.get(link.from_id)))
                                      for link in d.links if link.rel == Rel.REPLACES]
            case Action.DISPUTED:
                other = next((link.to_id for link in d.links if link.rel == Rel.CONFLICTS_WITH), None)
                report.disputed.append(Disputed(fact_id=f.id, claim=f.statement, reason=f.authority,
                                                stated_by=_stated_by(f), conflicts_with=other))
            case Action.PENDING:
                report.pending.append(Pending(fact_id=f.id, statement=f.statement,
                                              needs_approval_from=f.approval_required_from))
            case Action.ENDED:
                report.ended += [Ended(fact_id=c.fact_id, valid_to=c.valid_to.isoformat()) for c in d.closes]
    report.affected = [AffectedItem(fact_id=a.id if a.node == Node.FACT else None,
                                    entity_id=a.id if a.node == Node.ENTITY else None,
                                    name=a.label, because_of=a.because_of) for a in affected]
    return report
