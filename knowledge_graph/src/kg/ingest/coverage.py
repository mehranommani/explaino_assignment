"""Checks that the model accounted for every sentence of a chunk: each one is cited by a claim or relation,
or listed as left out with a reason. A sentence nobody cited was silently skipped. Sentences are found by
punctuation and layout only (sentence ends, list items, table rows), so this works for any text and language."""

import re
import unicodedata
from dataclasses import dataclass, field

MIN_WORDS = 4  # shorter pieces are labels ("Reason.", "Points to observe."), not statements
RUN = 4  # a sentence counts as cited when a passage shares this many consecutive words with it

_WORD = re.compile(r"\w+")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_ITEM = re.compile(r"^\s*(?:[-*•·–]|\d+[.)]|\[[ x]\])\s+")
_TABLE_RULE = re.compile(r"^\|(?:\s*:?-{3,}:?\s*\|)+\s*$")


@dataclass
class Coverage:
    sentences: int = 0
    covered: int = 0
    missing: list[str] = field(default_factory=list)  # sentences no claim, relation or left-out entry cites

    def add(self, other: "Coverage") -> None:
        self.sentences += other.sentences
        self.covered += other.covered
        self.missing += other.missing

    def as_dict(self, shown: int = 20) -> dict:
        share = round(self.covered / self.sentences, 3) if self.sentences else 1.0
        return {"sentences": self.sentences, "covered": self.covered, "share": share,
                "missing": self.missing[:shown]}


def _table_rows(lines: list[str]) -> list[str]:
    """Body rows of a Markdown table; the header row only names the columns."""
    out = []
    for i, line in enumerate(lines):
        header = i + 1 < len(lines) and _TABLE_RULE.match(lines[i + 1])
        if not _TABLE_RULE.match(line) and not header:
            out.append(line)
    return out


def sentences(text: str) -> list[str]:
    """Statements of a text: sentences, list items and table rows. Headings and short labels are skipped."""
    out: list[str] = []
    table: list[str] = []
    paragraph: list[str] = []  # lines of the current paragraph or list item

    def flush_text() -> None:
        if paragraph:
            out.extend(_SENTENCE_END.split(" ".join(paragraph)))
            paragraph.clear()

    for raw in text.splitlines() + [""]:
        line = raw.strip()
        if line.startswith("|"):
            flush_text()
            table.append(line)
            continue
        if table:
            out.extend(_table_rows(table))
            table.clear()
        if not line or line.startswith("#"):
            flush_text()
        elif _ITEM.match(line):
            flush_text()
            paragraph.append(line)
        else:
            paragraph.append(line)
    return [s.strip() for s in out if len(_WORD.findall(s)) >= MIN_WORDS]


def _runs(text: str) -> set[tuple[str, ...]]:
    words = _WORD.findall(unicodedata.normalize("NFKC", text).casefold())
    return {tuple(words[i:i + RUN]) for i in range(max(1, len(words) - RUN + 1))}


def check(text: str, passages: list[str]) -> Coverage:
    cited: set[tuple[str, ...]] = set()
    for p in passages:
        cited |= _runs(p)
    found = sentences(text)
    missing = [s for s in found if not _runs(s) & cited]
    return Coverage(len(found), len(found) - len(missing), missing)
