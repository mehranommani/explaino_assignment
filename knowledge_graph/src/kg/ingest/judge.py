"""Asks the model "is this the same thing?" for entities and "is this the same attribute?". Only
for what exact matching could not settle, and in batches. The model may only pick one of the ids it is offered;
anything else counts as "no match"."""

from dataclasses import dataclass, field
from enum import StrEnum

from pydantic import BaseModel

from kg.graph.models import Entity, Source
from kg.llm.base import LLMProvider
from kg.llm.structured import complete_model

PROMPT_VERSION = "resolve-v5"
BATCH = 15

ENTITY_SYSTEM = """You help maintain a knowledge base about how a company works. Each numbered MENTION is a name as written in a source, with the context it appeared in. Under it are CANDIDATES: things already in the knowledge base. Decide for each mention how it relates to the candidates. There are three answers:

- "same": the mention is the same real thing as one candidate. Give that candidate's id.
- "instance_of": the mention is one specific case, member or example of a general candidate: a category, class or type of things. A named exception and the general class "location exception", one city and "location", one numbered decision and "decision note". Give the general candidate's id. The mention stays its own thing; it is not merged.
- "different": no candidate is the same thing and none is its category. Give null.

Answer "same" when it is the same real thing: spelling or language variants, abbreviations, singular and plural, a descriptive paraphrase ("the big bridge at the port" for a named bridge), a shorter or fuller form of a name, a person's first name or surname or title plus surname when the context makes the person clear (same site, same speaker), a role named by a shorter form.

Under a candidate you may see FACTS stored about it, and each mention carries the sentence it was found in. Use them: a mention and a candidate that are about the same step, rule or thing because they state the same kind of value for the same property (both give the time of a freeze, both give a cut-off for the same orders) are the same thing even when they are named differently ("Freeze rule", "tour plan freeze", "Transport plan freeze").

Answer "different" when no candidate is the same thing. Things that are only related are different things: a process and one of its steps; an order cut-off and a freight cut-off; two locations; two roles, even when their titles share a word (Process Manager and Warehouse Manager are different roles); two people who share a first name but not a site; a rule and the document that contains it; different order types, goods classes or tour types (for example retail orders and port orders); a person and their role. The same role at different sites is the same role. The site of a source only says where it was written, not where the mentioned thing is: a description that fits a candidate (\"the big bridge at the port\" and a candidate described as the large bridge at the port) is a match whatever the site. A specific case is never "same" as its category: when the mention is one of the things a candidate describes in general, answer "instance_of". When unsure answer "different": a wrong merge corrupts the knowledge base. But a missed merge splits the facts of one thing over several names, so answer with the candidate when the facts and the sentence show that it is the same thing.

Return one decision per mention: its number, a short reason, the answer (same, instance_of or different) and the candidate id or null."""

ATTRIBUTE_SYSTEM = """You help maintain a knowledge base about how a company works. Each numbered item is a NEW attribute name about a subject, followed by EXISTING attribute names already stored for that subject. Decide whether the new name means the same as one existing name: same property, only worded differently ("time of freeze" and "freeze time"; "cut-off" and "cut-off time"). A different property is not the same even if related ("freeze time" and "freeze duration"; "who decides" and "who approves"). Answer with the existing name exactly as written, or null if none is the same. When unsure answer null. Return one decision per item: its number, the existing name or null."""


QUESTION_PROMPT_VERSION = "question-v1"
QUESTION_SYSTEM = """You help find what an employee's question is about in a knowledge base about how a company works. You get the QUESTION, one PHRASE taken from it, and CANDIDATES: things in the knowledge base. Say which candidates the phrase points at, in the sense the question uses it.

A candidate counts when it is the thing itself under another name (a shorter, longer or paraphrased form, an abbreviation, singular or plural, another language), or the step, rule, role or place the question is really about: "tour plan" in "When is the tour plan frozen?" points at the candidate about freezing the tour plan. Pick at most two candidates. Pick none when no candidate fits. A candidate that is only related does not count: another step of the same process, another place, another role, an unrelated rule. Names may carry a prefix or suffix that is not part of the meaning (for example a test marker); ignore it.

Return the ids of the chosen candidates (an empty list for none) and a short reason."""


class QuestionDecision(BaseModel):
    matches: list[str]
    reason: str


class Verdict(StrEnum):
    SAME = "same"
    INSTANCE_OF = "instance_of"
    DIFFERENT = "different"


class EntityDecision(BaseModel):
    mention: int
    reason: str  # first, so the answer follows from it
    relation: Verdict
    match: str | None


@dataclass(frozen=True)
class JudgeAnswer:
    id: str  # an offered candidate
    relation: Verdict  # SAME or INSTANCE_OF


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
    facts: dict[str, list[str]] = field(default_factory=dict)  # candidate id -> a few statements stored about it


def _entity_lines(i: int, case: MentionCase) -> str:
    lines = [f"MENTION {i}: {case.name} (kind: {case.kind})"]
    if case.description:
        lines.append(f"  description: {case.description}")
    lines.append(f"  context: {case.context}")
    for c in case.candidates:
        extra = f"; also called: {', '.join(c.aliases)}" if c.aliases else ""
        desc = f"; {c.description}" if c.description else ""
        lines.append(f"  - id: {c.id} | {c.name} (kind: {c.kind}){extra}{desc}")
        if stored := case.facts.get(c.id):
            lines.append("      FACTS: " + " | ".join(stored))
    return "\n".join(lines)


def source_context(source: Source) -> str:
    """Where the mention was written. The speaker's own role is left out on purpose: it misled the
    judge about other people's roles (the interviewer's "Process Manager" became "Warehouse Manager")."""
    where = f"; site: {source.location}" if source.location else ""
    return f"source {source.id} ({source.kind}){where}"


def judge_entities(llm: LLMProvider, cases: list[MentionCase]) -> list[JudgeAnswer | None]:
    """For each case the candidate it is the same as or an instance of; None if different. A made-up id or a
    missing decision counts as different."""
    answers: list[JudgeAnswer | None] = []
    for start in range(0, len(cases), BATCH):
        batch = cases[start:start + BATCH]
        user = "\n\n".join(_entity_lines(i, c) for i, c in enumerate(batch))
        out = complete_model(llm, "resolve", [{"role": "system", "content": ENTITY_SYSTEM},
                                              {"role": "user", "content": user}], EntityJudgement)
        by_mention = {d.mention: d for d in out.decisions}
        for i, case in enumerate(batch):
            d = by_mention.get(i)
            offered = d is not None and d.relation != Verdict.DIFFERENT and d.match in {c.id for c in case.candidates}
            answers.append(JudgeAnswer(d.match, d.relation) if offered else None)
    return answers


def judge_question_phrase(llm: LLMProvider, question: str, phrase: str, candidates: list[Entity]) -> list[str]:
    """Ids of the candidates a phrase of a question points at. Only offered ids can come back."""
    lines = [f"  - id: {c.id} | {c.name} (kind: {c.kind})" + (f"; also called: {', '.join(c.aliases)}" if c.aliases else "")
             + (f"; {c.description}" if c.description else "") for c in candidates]
    user = f"QUESTION: {question}\nPHRASE: {phrase}\nCANDIDATES:\n" + "\n".join(lines)
    out = complete_model(llm, "resolve", [{"role": "system", "content": QUESTION_SYSTEM},
                                          {"role": "user", "content": user}], QuestionDecision)
    offered = {c.id for c in candidates}
    return [m for m in dict.fromkeys(out.matches) if m in offered][:2]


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
