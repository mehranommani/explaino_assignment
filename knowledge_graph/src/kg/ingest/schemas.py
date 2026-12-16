"""What the extraction step returns. These models are also the JSON schema sent to the model, so
every field is required (optional means nullable) and nothing is limited beyond its type."""

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

from kg.ingest.coverage import Coverage

StatementType = Literal["rule", "practice", "example", "counterfactual", "anecdote", "small_talk", "commentary"]
RuleClass = Literal["company-wide rule", "location exception", "internal warehouse procedure",
                    "process document content", "described practice", "governance policy"]
LOCATION_EXCEPTION = "location exception"
COMPANY_WIDE_RULE = "company-wide rule"
ChangeWay = Literal["decision note", "explicit statement", "approved document version", "change request"]
ChangeType = Literal["states", "changes", "ends", "proposes", "approves", "confirms_unchanged"]
Precision = Literal["day", "month", "year", "unknown"]
RelationType = Literal["PART_OF", "OWNED_BY", "HAS_ROLE", "MEMBER_OF", "APPLIES_AT"]


class ExtractedClaim(BaseModel):
    statement: str
    subject_name: str
    subject_kind: str
    attribute: str
    value: str
    value_type: str
    where: str
    for_what: list[str]
    statement_type: StatementType
    reason: str
    claims_to_be_rule: bool
    rule_class: RuleClass
    speaker_person: str | None
    speaker_role: str | None
    date_phrase: str | None
    proposed_valid_from: str | None
    precision: Precision
    decision_refs: list[str]
    change_type: ChangeType
    principle: str
    change_way: ChangeWay | None = None  # a governance claim whose value is a way of changing, from the fixed list
    depends_on: list[str]
    list_item: bool
    passage: str
    confidence: float


class ExtractedEntity(BaseModel):
    name: str
    kind: str
    description: str
    aliases: list[str]


class ExtractedRelation(BaseModel):
    from_name: str
    from_kind: str
    relation: RelationType
    to_name: str
    to_kind: str
    order: int | None
    passage: str


class LeftOut(BaseModel):
    """A sentence of the chunk that carries no claim, with the reason it was left out."""

    passage: str
    reason: str


class ChunkExtraction(BaseModel):
    claims: list[ExtractedClaim]
    entities: list[ExtractedEntity]
    relations: list[ExtractedRelation]
    left_out: list[LeftOut] = Field(default_factory=list)  # required in the model's schema like every field


class Claim(ExtractedClaim):
    """A claim that passed the gate, with where it came from."""

    chunk: int

    @property
    def kind(self) -> Literal["rule", "practice"]:
        return "rule" if self.statement_type == "rule" else "practice"


class Relation(ExtractedRelation):
    chunk: int


class DroppedStatement(BaseModel):
    statement: str
    type: str  # a statement type, or unanchored / unverified / incomplete
    reason: str
    passage: str
    chunk: int


@dataclass(frozen=True)
class KnownEntity:
    name: str
    kind: str
    aliases: tuple[str, ...] = ()


@dataclass
class ExtractionResult:
    claims: list[Claim] = field(default_factory=list)
    entities: list[ExtractedEntity] = field(default_factory=list)
    relations: list[Relation] = field(default_factory=list)
    dropped: list[DroppedStatement] = field(default_factory=list)
    coverage: Coverage = field(default_factory=Coverage)
