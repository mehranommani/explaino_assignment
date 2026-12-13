"""Turn an incoming source (JSON, Markdown, PDF, image) into a Source plus optional images."""

import base64
import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime

import yaml
from pypdf import PdfReader

from kg.graph.models import Source
from kg.llm.base import ImageInput


class ParseError(ValueError):
    pass


@dataclass
class ParsedSource:
    source: Source
    images: list[ImageInput] = field(default_factory=list)


_ALIASES = {"source_id": "id", "type": "kind", "interviewee": "author"}
_FIELDS = set(Source.model_fields) - {"extra", "dropped", "ingested_on", "content_hash", "content"}
_DATES = ("date", "effective_from")
_META_KEYS = _FIELDS | set(_ALIASES) | {"interviewer", "duration_minutes", "applies_to"}
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def _as_date(name: str, value) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        raise ParseError(f"{name}: expected YYYY-MM-DD, got {str(value)!r}") from None


def _visible_to(value) -> list[str]:
    if value in (None, ""):
        return []
    items = value if isinstance(value, list) else str(value).split(",")
    return [" ".join(str(i).split()) for i in items if str(i).strip()]


def normalise_metadata(raw: dict) -> dict:
    """Map field aliases, parse dates and the visible_to list; unknown fields go to `extra`."""
    meta: dict = {}
    extra: dict = {}
    for key, value in raw.items():
        name = _ALIASES.get(key, key)
        if key == "interviewee" and raw.get("author"):
            extra[key] = value
        elif name in _FIELDS:
            meta[name] = value
        elif key not in ("content", "image_base64", "mime"):
            extra[key] = value
    for name in _DATES:
        meta[name] = _as_date(name, meta.get(name))
    meta["visible_to"] = _visible_to(meta.get("visible_to"))
    for name in ("version", "title", "author", "role", "location", "status", "approved_by", "replaces"):
        if meta.get(name) is not None:
            meta[name] = " ".join(str(meta[name]).split())
    if not meta.get("id") or not meta.get("kind"):
        raise ParseError("metadata needs an id (source_id) and a kind (type)")
    meta["id"] = str(meta["id"]).strip()
    meta["extra"] = extra
    return meta


def content_hash(source: Source, images: list[ImageInput]) -> str:
    """Over content, images and metadata, so a changed visible_to or version is not skipped."""
    h = hashlib.sha256()
    meta = source.model_dump(mode="json", exclude={"ingested_on", "content_hash", "dropped"})
    h.update(json.dumps(meta, sort_keys=True, ensure_ascii=False).encode())
    for img in images:
        h.update(hashlib.sha256(img.data).digest())
    return h.hexdigest()


def _build(raw: dict, content: str, images: list[ImageInput] | None = None) -> ParsedSource:
    images = images or []
    source = Source(**normalise_metadata(raw), content=content.strip())
    source.content_hash = content_hash(source, images)
    return ParsedSource(source, images)


def from_json(payload: dict) -> ParsedSource:
    images = []
    if payload.get("image_base64"):
        images = [ImageInput(base64.b64decode(payload["image_base64"]), payload.get("mime", "image/png"))]
    content = payload.get("content") or ""
    if not content and not images:
        raise ParseError("content is empty")
    return _build(payload, content, images)


_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)


def from_markdown(text: str, defaults: dict | None = None) -> ParsedSource:
    m = _FRONT.match(text.lstrip("\ufeff"))
    if not m:
        raise ParseError("no front matter: expected a block between two '---' lines")
    try:
        raw = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as err:
        raise ParseError(f"front matter is not valid YAML: {type(err).__name__}") from None
    if not isinstance(raw, dict):
        raise ParseError("front matter must be key: value pairs")
    return _build({**(defaults or {}), **raw}, m.group(2))


_PAGE_FOOTER = re.compile(r"^\s*\d+\s*/\s*\d+\s*$")
_KEY_LINE = re.compile(r"^\s*([a-z][a-z_]*)\s{2,}(\S.*)$")


def _pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [p.extract_text(extraction_mode="layout") for p in reader.pages]
    except Exception as err:  # pypdf raises many types on bad input
        raise ParseError(f"cannot read PDF: {type(err).__name__}") from None
    lines = [ln.strip() for page in pages for ln in page.splitlines()]
    text = "\n".join(ln for ln in lines if not _PAGE_FOOTER.match(ln))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _split_pdf_metadata(text: str) -> tuple[dict, str]:
    """The metadata block is the run of paragraphs that start with a known lower-case key
    (id, type, title, ...); wrapped values continue on the next line."""
    paragraphs = re.split(r"\n\s*\n", text)
    raw: dict = {}
    used = 0
    for i, para in enumerate(paragraphs):
        first = _KEY_LINE.match(para.splitlines()[0])
        if first and first.group(1) in _META_KEYS:
            raw[first.group(1)] = " ".join(" ".join(para.split()).split(" ")[1:])
            used = i + 1
        elif raw:
            break
    if not raw:
        raise ParseError("no metadata block (id, type, ...) found in the PDF")
    return raw, "\n\n".join(paragraphs[used:])


def from_pdf(data: bytes, defaults: dict | None = None) -> ParsedSource:
    raw, body = _split_pdf_metadata(_pdf_text(data))
    return _build({**(defaults or {}), **raw}, body)


def from_image(data: bytes, mime: str, metadata: dict) -> ParsedSource:
    return _build({"kind": "image", **metadata}, "", [ImageInput(data, mime)])


def parse_file(filename: str, data: bytes, metadata: dict | None = None) -> ParsedSource:
    """Dispatch on the extension. `metadata` supplies or overrides fields (needed for images)."""
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext in IMAGE_TYPES:
        return from_image(data, IMAGE_TYPES[ext], metadata or {})
    if ext == ".pdf":
        return from_pdf(data, metadata)
    if ext in (".md", ".markdown", ".txt"):
        return from_markdown(data.decode("utf-8-sig"), metadata)
    raise ParseError(f"unsupported file type {ext or filename!r}")
