"""Cuts a source into parts for extraction. A part never cuts a sentence in half: it breaks only
at a paragraph, a heading or a new speaker. Offsets point into the source text."""

import re
from dataclasses import dataclass, replace

from kg.graph.models import Source

CHUNK_MAX = 3500
CONTEXT_MAX = 600

_MD_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_NUM_HEADING = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+([A-ZÄÖÜ][^\n]{2,90})$")
_SPEAKER = re.compile(r"^((?:Dr\.|Prof\.)?\s?[A-ZÄÖÜ][\w.'’-]*(?:\s+[A-ZÄÖÜ][\w.'’-]*){0,3}):\s")
_STAMP = re.compile(r"\[(\d{1,2}:\d{2}(?::\d{2})?)\]")
_BLANK = re.compile(r"\n[ \t]*\n")


@dataclass(frozen=True)
class Chunk:
    index: int
    text: str
    start: int
    end: int
    context: str = ""  # heading path, or the question the answer responds to
    speaker: str | None = None
    timestamp: str | None = None


MIN_SPLIT = 400  # a shorter chunk is not cut again


def halves(chunk: "Chunk") -> list["Chunk"]:
    """The chunk cut in two near its middle, at a blank line, else a line break, else a sentence end. For
    text so dense that its extraction does not fit one answer. Empty if there is nowhere to cut."""
    text = chunk.text
    if len(text) < MIN_SPLIT:
        return []
    for pattern in (r"\n[ \t]*\n", r"\n", r"(?<=[.;:!?])\s"):
        cuts = [m for m in re.finditer(pattern, text) if len(text) // 5 < m.start() < len(text) * 4 // 5]
        if cuts:
            cut = min(cuts, key=lambda m: abs(m.start() - len(text) // 2))
            first, second = text[: cut.start()], text[cut.end():]
            return [replace(chunk, text=first, end=chunk.start + len(first)),
                    replace(chunk, text=second, start=chunk.start + cut.end())]
    return []


def _trim(content: str, start: int, end: int) -> tuple[int, int]:
    while start < end and content[start].isspace():
        start += 1
    while end > start and content[end - 1].isspace():
        end -= 1
    return start, end


def _paragraphs(content: str, start: int, end: int) -> list[tuple[int, int]]:
    out, pos = [], start
    for m in _BLANK.finditer(content, start, end):
        out.append((pos, m.start()))
        pos = m.end()
    out.append((pos, end))
    return [t for t in (_trim(content, s, e) for s, e in out) if t[0] < t[1]]


def _pack(content: str, start: int, end: int, limit: int = CHUNK_MAX) -> list[tuple[int, int]]:
    """Greedy groups of whole paragraphs; one longer paragraph stays whole."""
    groups: list[list[int]] = []
    for s, e in _paragraphs(content, start, end):
        if groups and e - groups[-1][0] <= limit:
            groups[-1][1] = e
        else:
            groups.append([s, e])
    return [(s, e) for s, e in groups]


def _chunks(content: str, spans: list[tuple[int, int]], **common) -> list[dict]:
    return [dict(text=content[s:e], start=s, end=e, **common) for s, e in spans]


def _number(items: list[dict]) -> list[Chunk]:
    return [Chunk(index=i, **item) for i, item in enumerate(items)]


def _lines(content: str):
    pos = 0
    for line in content.split("\n"):
        yield pos, pos + len(line), line
        pos += len(line) + 1


def chunk_paragraphs(content: str) -> list[Chunk]:
    return _number(_chunks(content, _pack(content, 0, len(content))))


_SENTENCE_END = re.compile(r"[.!?]\s+\S")


def _numbered_heading(line: str, next_line: str) -> tuple[int, str] | None:
    """A short numbered line that is not a sentence: no sentence end inside or at the end, and the
    next line does not carry on its sentence (a wrapped numbered list item is not a heading)."""
    n = _NUM_HEADING.match(line)
    if (not n or n[2].rstrip().endswith((".", ":", ";", ",")) or len(n[2].split()) > 10
            or _SENTENCE_END.search(n[2]) or next_line[:1].islower()):
        return None
    return n[1].count(".") + 1, f"{n[1]} {n[2]}"


def _headings(content: str) -> list[tuple[int, int, int, str]]:
    """(line start, line end, depth, title). Markdown headings when the source has them (a PDF gets
    them from its font sizes); the numbered pattern only for plain text without any."""
    lines = list(_lines(content))
    marked = [(s, e, len(m[1]), m[2]) for s, e, line in lines if (m := _MD_HEADING.match(line))]
    if marked:
        return marked
    out = []
    for i, (s, e, line) in enumerate(lines):
        found = _numbered_heading(line, lines[i + 1][2].lstrip() if i + 1 < len(lines) else "")
        if found:
            out.append((s, e, *found))
    return out


def chunk_sections(content: str) -> list[Chunk]:
    """One chunk per section body, with the heading path as context."""
    stack: list[tuple[int, str]] = []
    sections: list[tuple[str, int, int]] = []
    current_path, body_start = "", 0
    for s, e, depth, title in _headings(content):
        sections.append((current_path, body_start, s))
        while stack and stack[-1][0] >= depth:
            stack.pop()
        stack.append((depth, title))
        current_path = " > ".join(t for _, t in stack)
        body_start = e + 1
    sections.append((current_path, body_start, len(content)))
    items: list[dict] = []
    for path, s, e in sections:
        s, e = _trim(content, s, min(e, len(content)))
        if s < e:
            items += _chunks(content, _pack(content, s, e), context=path)
    return _number(items)


def _norm(name: str) -> str:
    return re.sub(r"^(dr|prof)\.?\s+", "", name.strip().casefold())


def _known_speakers(content: str, source: Source) -> set[str]:
    known = {_norm(source.author)} if source.author else set()
    interviewer = str(source.extra.get("interviewer", ""))
    if interviewer:
        known.add(_norm(re.sub(r"\(.*?\)", "", interviewer)))
    seen: dict[str, int] = {}
    for line in content.split("\n"):
        m = _SPEAKER.match(line)
        if m:
            seen[_norm(m[1])] = seen.get(_norm(m[1]), 0) + 1
    # A name that opens many lines is a speaker; "Note:" or "Result:" is not (needs 2+ words).
    known |= {n for n, c in seen.items() if c >= 3 and " " in n}
    return known


def chunk_interview(content: str, source: Source) -> list[Chunk]:
    """One chunk per answer; the interviewer's question travels as its context."""
    speakers = _known_speakers(content, source)
    turns: list[tuple[str, int, int]] = []  # name, text start, line start
    for s, e, line in _lines(content):
        m = _SPEAKER.match(line)
        if m and _norm(m[1]) in speakers:
            turns.append((m[1], s + m.end(), s))
    if len(turns) < 2:
        return chunk_paragraphs(content)
    author = _norm(source.author) if source.author else None
    question = ""
    items: list[dict] = []
    for i, (name, text_start, _) in enumerate(turns):
        end = turns[i + 1][2] if i + 1 < len(turns) else len(content)
        s, e = _trim(content, text_start, end)
        is_answer = _norm(name) == author if author else i % 2 == 1
        if not is_answer:
            question = f"{name}: {content[s:e]}"[-CONTEXT_MAX:]
            continue
        for ps, pe in _pack(content, s, e):
            stamp = _STAMP.search(content, ps, pe)
            items += _chunks(content, [(ps, pe)], context=question, speaker=name,
                             timestamp=stamp[1] if stamp else None)
    return _number(items)


def chunk_source(source: Source, has_images: bool = False) -> list[Chunk]:
    kind = source.kind.lower()
    if kind == "image" or (has_images and not source.content.strip()):  # the type may be any word, e.g. a sketch
        return [Chunk(index=0, text="", start=0, end=0)]
    if "interview" in kind:
        return chunk_interview(source.content, source)
    if "document" in kind:
        return chunk_sections(source.content)
    return chunk_paragraphs(source.content)
