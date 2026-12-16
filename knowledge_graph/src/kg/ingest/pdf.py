"""Read a PDF into Markdown-like text from its layout: ruled tables become Markdown tables (one row per
line), lines set larger than the body text become `#` headings, and vertical gaps become paragraph
breaks. A table-unaware reader interleaves the cells of a row with the next line, and a pattern on
plain text takes a wrapped numbered sentence for a heading; reading the structure avoids both."""

import io
import re
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass

import pdfplumber

READER_VERSION = "pdfplumber-md-1"  # part of the content fingerprint: a new reader means new text

_PAGE_FOOTER = re.compile(r"^\s*\d+\s*/\s*\d+\s*$")
_PARAGRAPH_GAP = 0.8  # a vertical gap above this share of the font size starts a new paragraph
_LARGER = 0.5  # points above the body size that make a line a heading


class PdfError(ValueError):
    pass


@dataclass
class PdfText:
    metadata: dict[str, str] | None  # from a key/value table, if the PDF has one
    body: str  # the text after the metadata table, or all text if there is none


@dataclass
class _Line:
    top: float
    bottom: float
    text: str
    size: float  # the smallest glyph: a line is a heading only if all of it is set large


@dataclass
class _Table:
    top: float
    rows: list[list[str]]


_DASH_WRAP = re.compile(r"([-\u2013\u2014])\s*\n\s*")


def _cell(value: str | None) -> str:
    """A cell wrapped after a dash ("15:00–\n17:00") is one token; other wraps are spaces."""
    text = _DASH_WRAP.sub(r"\1", value or "")
    return " ".join(text.split())


def _rows(table) -> list[list[str]]:
    rows = [[_cell(c) for c in row] for row in table.extract()]
    return [r for r in rows if any(r)]


def markdown_table(rows: list[list[str]]) -> str:
    width = max(len(r) for r in rows)
    rows = [[c.replace("|", "\\|") for c in r] + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * width]
    lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(lines)


def _is_metadata(rows: list[list[str]], keys: Collection[str]) -> bool:
    return len(rows) >= 2 and all(len(r) == 2 and r[0] in keys for r in rows)


def _lines(page, boxes: list[tuple]) -> list[_Line]:
    def outside(obj) -> bool:
        x = (obj["x0"] + obj["x1"]) / 2
        y = (obj["top"] + obj["bottom"]) / 2
        return not any(x0 <= x <= x1 and top <= y <= bottom for x0, top, x1, bottom in boxes)

    out = []
    for ln in page.filter(outside).extract_text_lines(return_chars=True):
        glyphs = [c for c in ln["chars"] if c["text"].strip()]
        if glyphs and not _PAGE_FOOTER.match(ln["text"]):
            out.append(_Line(ln["top"], ln["bottom"], ln["text"].strip(), min(c["size"] for c in glyphs)))
    return out


def _body_size(pdf) -> float:
    sizes = Counter(round(c["size"], 1) for page in pdf.pages for c in page.chars if c["text"].strip())
    return sizes.most_common(1)[0][0] if sizes else 0.0


def _render(items: list, body: float) -> str:
    large = {round(it.size, 1) for it in items if isinstance(it, _Line) and it.size > body + _LARGER}
    levels = {size: i + 1 for i, size in enumerate(sorted(large, reverse=True))}
    blocks: list[list] = []  # [kind, text]: kind is "table", "heading" or "text"
    prev = None
    for it in items:
        if isinstance(it, _Table):
            blocks.append(["table", markdown_table(it.rows)])
            prev = it
            continue
        level = levels.get(round(it.size, 1))
        kind = "heading" if level else "text"
        # Gap 0 on a new page: a paragraph runs on across the page break.
        gap = it.top - prev.bottom if isinstance(prev, _Line) and it.top > prev.top else 0.0
        joins = (isinstance(prev, _Line) and blocks[-1][0] == kind and gap <= it.size * _PARAGRAPH_GAP
                 and (kind == "text" or round(prev.size, 1) == round(it.size, 1)))
        if joins:
            blocks[-1][1] += (" " if kind == "heading" else "\n") + it.text
        else:
            blocks.append([kind, "#" * level + " " + it.text if level else it.text])
        prev = it
    return "\n\n".join(text for _, text in blocks)


def read_pdf(data: bytes, metadata_keys: Collection[str] = ()) -> PdfText:
    """`metadata_keys`: a first-page table whose rows are all `key | value` with these keys is the
    metadata block; it and everything above it (the title) are not part of the body."""
    try:
        pdf = pdfplumber.open(io.BytesIO(data))
    except Exception as err:  # pdfminer raises many types on bad input
        raise PdfError(f"cannot read PDF: {type(err).__name__}") from None
    with pdf:
        try:
            body = _body_size(pdf)
            items: list = []
            metadata = None
            for number, page in enumerate(pdf.pages):
                tables = page.find_tables()
                page_items: list = [_Table(t.bbox[1], rows) for t in tables if (rows := _rows(t))]
                page_items += _lines(page, [t.bbox for t in tables])
                page_items.sort(key=lambda it: it.top)
                meta = next((it for it in page_items if isinstance(it, _Table)
                             and _is_metadata(it.rows, metadata_keys)), None) if number == 0 else None
                if meta:
                    metadata = {k: v for k, v in meta.rows}
                    page_items = [it for it in page_items if it.top > meta.top]
                items += page_items
        except Exception as err:  # a damaged page
            raise PdfError(f"cannot read PDF: {type(err).__name__}") from None
    return PdfText(metadata, _render(items, body).strip())
