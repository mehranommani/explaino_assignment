"""LLM judge for "is this the same thing?" (entities) and "is this the same attribute?".
Called in batches and only for what exact matching could not settle. The judge may only
pick one of the offered ids; anything else counts as "no match"."""

from dataclasses import dataclass

from pydantic import BaseModel

from kg.graph.models import Entity, Source
from kg.llm.base import LLMProvider
from kg.llm.structured import complete_model

PROMPT_VERSION = "resolve-v3"
BATCH = 15

ENTITY_SYSTEM = """You help maintain a knowledge base about how a company works. Each numbered MENTION is a name as written in a source, with the context it appeared in. Under it are CANDIDATES: things already in the knowledge base. Decide for each mention whether it refers to exactly one candidate.

Answer with that candidate's id when it is the same real thing: spelling or language variants, abbreviations, singular and plural, a descriptive paraphrase ("the big bridge at the port" for a named bridge), a shorter or fuller form of a name, a person's first name or surname or title plus surname when the context makes the person clear (same site, same speaker), a role named by a shorter form.

Answer null when no candidate is the same thing. Things that are only related are different things: a process and one of its steps; an order cut-off and a freight cut-off; two locations; two roles, even when their titles share a word (Process Manager and Warehouse Manager are different roles); two people who share a first name but not a site; a rule and the document that contains it; different order types, goods classes or tour types (for example retail orders and port orders); a person and their role. The same role at different sites is the same role. The site of a source only says where it was written, not where the mentioned thing is: a description that fits a candidate (\"the big bridge at the port\" and a candidate described as the large bridge at the port) is a match whatever the site. When unsure answer null: a wrong merge corrupts the knowledge base, a missed merge only costs a duplicate.

Return one decision per mention: its number, the candidate id or null, and a short reason."""

ATTRIBUTE_SYSTEM = """You help maintain a knowledge base about how a company works. Each numbered item is a NEW attribute name about a subject, followed by EXISTING attribute names already stored for that subject. Decide whether the new name means the same as one existing name: same property, only worded differently ("time of freeze" and "freeze time"; "cut-off" and "cut-off time"). A different property is not the same even if related ("freeze time" and "freeze duration"; "who decides" and "who approves"). Answer with the existing name exactly as written, or null if none is the same. When unsure answer null. Return one decision per item: its number, the existing name or null."""


class EntityDecision(BaseModel):
    mention: int
    match: str | None
    reason: str


class EntityJudgement(BaseModel):
    decisions: list[EntityDecision]


class AttributeDecision(BaseModel):
    item: int
    match: str | None


class AttributeJudgement(BaseModel):
    decisions: list[AttributeDecision]


@dataclass(frozen=True)
class MentionCase:
    name: str
    kind: str
    description: str
    context: str
    candidates: list[Entity]


def _entity_lines(i: int, case: MentionCase) -> str:
    lines = [f"MENTION {i}: {case.name} (kind: {case.kind})"]
    if case.description:
        lines.append(f"  description: {case.description}")
    lines.append(f"  context: {case.context}")
    for c in case.candidates:
        extra = f"; also called: {', '.join(c.aliases)}" if c.aliases else ""
        desc = f"; {c.description}" if c.description else ""
        lines.append(f"  - id: {c.id} | {c.name} (kind: {c.kind}){extra}{desc}")
    return "\n".join(lines)


def source_context(source: Source) -> str:
    """Where the mention was written. The speaker's own role is left out on purpose: it misled the
    judge about other people's roles (the interviewer's "Process Manager" became "Warehouse Manager")."""
    where = f"; site: {source.location}" if source.location else ""
    return f"source {source.id} ({source.kind}){where}"


def judge_entities(llm: LLMProvider, cases: list[MentionCase]) -> list[str | None]:
    """For each case the id of the candidate it refers to, or None."""
    answers: list[str | None] = []
    for start in range(0, len(cases), BATCH):
        batch = cases[start:start + BATCH]
        user = "\n\n".join(_entity_lines(i, c) for i, c in enumerate(batch))
        out = complete_model(llm, "resolve", [{"role": "system", "content": ENTITY_SYSTEM},
                                              {"role": "user", "content": user}], EntityJudgement)
        by_mention = {d.mention: d.match for d in out.decisions}
        for i, case in enumerate(batch):
            match = by_mention.get(i)
            answers.append(match if match in {c.id for c in case.candidates} else None)
    return answers


def judge_attributes(llm: LLMProvider, items: list[tuple[str, str, list[str]]]) -> list[str | None]:
    """items: (subject name, new attribute, existing attributes). Returns the matching existing name or None."""
    answers: list[str | None] = []
    for start in range(0, len(items), BATCH):
        batch = items[start:start + BATCH]
        user = "\n\n".join(f"ITEM {i}: subject: {s}\n  NEW: {a}\n  EXISTING: " + " | ".join(ex)
                           for i, (s, a, ex) in enumerate(batch))
        out = complete_model(llm, "resolve", [{"role": "system", "content": ATTRIBUTE_SYSTEM},
                                              {"role": "user", "content": user}], AttributeJudgement)
        by_item = {d.item: d.match for d in out.decisions}
        for i, (_, _, existing) in enumerate(batch):
            match = by_item.get(i)
            answers.append(match if match in existing else None)
    return answers
