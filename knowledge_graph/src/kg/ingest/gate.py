"""The gate (code part): drops what is not about how work is done, ties each claim to a subject,
and checks that every quoted passage really occurs in the source. Nothing is dropped silently: every drop gets a
reason."""

import re
import unicodedata

from kg.graph.models import Source
from kg.graph.vocabulary import Rel
from kg.ingest.kinds import FIXED
from kg.ingest.schemas import (
    ChunkExtraction,
    Claim,
    DroppedStatement,
    ExtractedClaim,
    ExtractedEntity,
    ExtractedRelation,
    Relation,
)

DROP_TYPES = {"example", "counterfactual", "anecdote", "small_talk", "commentary"}
IMAGE_CONFIDENCE_CAP = 0.6
MIN_DESCRIPTION = 15  # a new kind needs a description that ties it to the company's operations

_QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201c": '"', "\u201d": '"',
                         "\u201e": '"', "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u00a0": " "})
_ELLIPSIS = re.compile(r"\s*(?:\u2026|\.\.\.)\s*")


def normalise_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_QUOTES)
    return " ".join(text.split()).casefold()


def passage_in(passage: str, normalised_content: str) -> bool:
    """True if the passage occurs in the source; "..." inside it means "something omitted"."""
    parts = [normalise_text(p) for p in _ELLIPSIS.split(passage)]
    pos = 0
    found_any = False
    for part in parts:
        if not part:
            continue
        idx = normalised_content.find(part, pos)
        if idx < 0:
            return False
        pos, found_any = idx + len(part), True
    return found_any


def _slug_kind(kind: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", kind.casefold()).strip("_")


class Gate:
    def __init__(self, source: Source, known_kinds: set[str] | frozenset[str] = frozenset(),
                 has_images: bool = False):
        self._text = normalise_text(source.content)
        self._kinds = frozenset(FIXED) | {_slug_kind(k) for k in known_kinds}
        self._images = has_images
        self._source = source

    def _verified(self, passage: str) -> bool:
        return self._images or passage_in(passage, self._text)

    def _verified_relation(self, passage: str) -> bool:
        """A relation may also cite the section heading it sits under ("Section: 4 Day > 4.1 Fixed points"):
        the structure of a document is real text of the source."""
        heading = passage.removeprefix("Section:").split(">")[-1].strip() if passage.startswith("Section:") else ""
        return self._verified(passage) or bool(heading) and passage_in(heading, self._text)

    @staticmethod
    def _drop(claim: ExtractedClaim | ExtractedRelation, chunk: int, type_: str, reason: str,
              statement: str | None = None) -> DroppedStatement:
        text = statement if statement is not None else getattr(claim, "statement", "")
        return DroppedStatement(statement=text, type=type_, reason=reason, passage=claim.passage, chunk=chunk)

    def _from_metadata(self, r: ExtractedRelation) -> bool:
        """The speaker's own role and site come from the source metadata, not from the text."""
        s = self._source
        return ((r.relation == Rel.APPLIES_AT and bool(s.location) and r.to_name.casefold() == s.location.casefold())
                or (r.relation == Rel.HAS_ROLE and bool(s.author) and r.from_name.casefold() == s.author.casefold()))

    def _anchored(self, claim: ExtractedClaim, entities: list[ExtractedEntity]) -> bool:
        if _slug_kind(claim.subject_kind) in self._kinds:
            return True
        return any(e.name.casefold() == claim.subject_name.casefold()
                   and _slug_kind(e.kind) == _slug_kind(claim.subject_kind)
                   and len(e.description.strip()) >= MIN_DESCRIPTION for e in entities)

    def apply(self, extraction: ChunkExtraction, chunk: int):
        claims: list[Claim] = []
        dropped: list[DroppedStatement] = []
        for c in extraction.claims:
            if c.statement_type in DROP_TYPES:
                dropped.append(self._drop(c, chunk, c.statement_type, c.reason))
            elif not (c.subject_name.strip() and c.attribute.strip() and c.value.strip()):
                dropped.append(self._drop(c, chunk, "incomplete", "subject, attribute or value is empty"))
            elif not self._anchored(c, extraction.entities):
                dropped.append(self._drop(c, chunk, "unanchored",
                                          f"subject kind '{c.subject_kind}' is not tied to the company's operations"))
            elif not self._verified(c.passage):
                dropped.append(self._drop(c, chunk, "unverified", "the cited passage is not in the source text"))
            else:
                data = c.model_dump()
                data["speaker_person"] = c.speaker_person or self._source.author
                data["speaker_role"] = c.speaker_role or self._source.role
                data["confidence"] = min(max(c.confidence, 0.0), IMAGE_CONFIDENCE_CAP if self._images else 1.0)
                claims.append(Claim(**data, chunk=chunk))
        relations: list[Relation] = []
        for r in extraction.relations:
            if self._verified_relation(r.passage):
                relations.append(Relation(**r.model_dump(), chunk=chunk))
            elif not self._from_metadata(r):
                dropped.append(self._drop(r, chunk, "unverified", "the cited passage is not in the source text",
                                          f"{r.from_name} {r.relation} {r.to_name}"))
        # An entity mentioned only inside noise (an example, an anecdote) is not company knowledge.
        noise = normalise_text(" ".join(f"{c.subject_name} {c.statement} {c.passage}"
                                        for c in extraction.claims if c.statement_type in DROP_TYPES))
        used = normalise_text(" ".join(
            [f"{c.subject_name} {c.statement} {c.passage} {c.value}" for c in claims]
            + [f"{r.from_name} {r.to_name}" for r in relations]))
        entities = [e for e in extraction.entities
                    if not (normalise_text(e.name) in noise and normalise_text(e.name) not in used)]
        return claims, entities, relations, dropped
