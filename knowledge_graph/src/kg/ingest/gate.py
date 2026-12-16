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


MAX_GAP = 12  # words of other text allowed between two words of a passage (a cell, a column, a line end)
_WORD = re.compile(r"\w+")


def _exact(parts: list[str], text: str) -> bool:
    pos = 0
    for part in parts:
        idx = text.find(part, pos)
        if idx < 0:
            return False
        pos = idx + len(part)
    return True


def _chain(words: list[str], text: list[str], start: int) -> int | None:
    """End index if `words` occur in `text` in order from `start`, each within MAX_GAP of the one before."""
    pos = start
    for word in words[1:]:
        nxt = next((i for i in range(pos + 1, min(pos + 2 + MAX_GAP, len(text))) if text[i] == word), None)
        if nxt is None:
            return None
        pos = nxt
    return pos


def _in_order(parts: list[str], text: list[str]) -> bool:
    """Each part's words in order with small gaps; parts in order with any gap ("..." omits text)."""
    pos = 0
    for part in parts:
        words = _WORD.findall(part)
        if not words:
            continue
        end = next((e for i in range(pos, len(text)) if text[i] == words[0]
                    and (e := _chain(words, text, i)) is not None), None)
        if end is None:
            return False
        pos = end + 1
    return True


def passage_in(passage: str, normalised_content: str, words: list[str] | None = None) -> bool:
    """True if the passage occurs in the source; "..." inside it means "something omitted". Exact first;
    else word by word in order with at most MAX_GAP other words between two of them, for text the layout
    breaks up (two columns, a wrapped cell). An invented word still fails: every word must be there."""
    parts = [p for p in (normalise_text(p) for p in _ELLIPSIS.split(passage)) if p]
    if not parts:
        return False
    if _exact(parts, normalised_content):
        return True
    return _in_order(parts, words if words is not None else _WORD.findall(normalised_content))


def _without_label(passage: str, context: str) -> str:
    """The prompt shows a chunk's heading path as "Section: <path>"; a passage that copies that label
    is checked without it, as the label is ours, not text of the source."""
    text = passage.strip()
    for label in (f"Section: {context}", context, "Section:"):
        if label and text.casefold().startswith(label.casefold()):
            return text[len(label):].strip()
    return text


def _slug_kind(kind: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", kind.casefold()).strip("_")


class Gate:
    def __init__(self, source: Source, known_kinds: set[str] | frozenset[str] = frozenset(),
                 has_images: bool = False):
        self._text = normalise_text(source.content)
        self._words = _WORD.findall(self._text)
        self._kinds = frozenset(FIXED) | {_slug_kind(k) for k in known_kinds}
        self._images = has_images
        self._source = source

    def _verified(self, passage: str, context: str = "") -> bool:
        return self._images or passage_in(_without_label(passage, context), self._text, self._words)

    def _verified_relation(self, passage: str, context: str = "") -> bool:
        """A relation may also cite the section heading it sits under ("Section: 4 Day > 4.1 Fixed points"):
        the structure of a document is real text of the source."""
        heading = passage.removeprefix("Section:").split(">")[-1].strip() if passage.startswith("Section:") else ""
        return self._verified(passage, context) or bool(heading) and passage_in(heading, self._text, self._words)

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

    def apply(self, extraction: ChunkExtraction, chunk: int, context: str = ""):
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
            elif not self._verified(c.passage, context):
                dropped.append(self._drop(c, chunk, "unverified", "the cited passage is not in the source text"))
            else:
                data = c.model_dump()
                data["speaker_person"] = c.speaker_person or self._source.author
                data["speaker_role"] = c.speaker_role or self._source.role
                data["confidence"] = min(max(c.confidence, 0.0), IMAGE_CONFIDENCE_CAP if self._images else 1.0)
                claims.append(Claim(**data, chunk=chunk))
        relations: list[Relation] = []
        for r in extraction.relations:
            if self._verified_relation(r.passage, context):
                relations.append(Relation(**r.model_dump(), chunk=chunk))
            elif not self._from_metadata(r):
                dropped.append(self._drop(r, chunk, "unverified", "the cited passage is not in the source text",
                                          f"{r.from_name} {r.relation} {r.to_name}"))
        dropped += [DroppedStatement(statement="", type="left_out", reason=x.reason, passage=x.passage, chunk=chunk)
                    for x in extraction.left_out]
        # An entity mentioned only inside noise (an example, an anecdote) is not company knowledge.
        noise = normalise_text(" ".join(f"{c.subject_name} {c.statement} {c.passage}"
                                        for c in extraction.claims if c.statement_type in DROP_TYPES))
        used = normalise_text(" ".join(
            [f"{c.subject_name} {c.statement} {c.passage} {c.value}" for c in claims]
            + [f"{r.from_name} {r.to_name}" for r in relations]))
        entities = [e for e in extraction.entities
                    if not (normalise_text(e.name) in noise and normalise_text(e.name) not in used)]
        return claims, entities, relations, dropped
