"""Stable ids: the same input always gives the same id, whatever the ingestion order."""

import hashlib
import re
import unicodedata

COMPANY_WIDE = "company-wide"
_TIME_TYPES = {"time", "time_range"}
_GERMAN = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "Ä": "ae", "Ö": "oe", "Ü": "ue"})


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.translate(_GERMAN))
    text = text.encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def entity_id(kind: str, name: str) -> str:
    return f"ent:{slug(kind).replace('-', '_')}:{slug(name)}"


def _time(part: str, dot_ok: bool) -> str | None:
    m = re.fullmatch(r"(\d{1,2})([:.])(\d{2})(?:\s*(?:uhr|h))?", part)
    if not m or (m[2] == "." and not dot_ok):
        return None
    hour, minute = int(m[1]), int(m[3])
    return f"{hour:02d}:{minute:02d}" if hour <= 23 and minute <= 59 else None


def normalise_value(value: str, value_type: str | None = None) -> str:
    """Whitespace, case and time notation ("17.30" == "17:30"). The dot form is only read as a
    time when the value is typed as one, so "3.50" stays a number."""
    v = " ".join(value.split()).casefold()
    dot_ok = value_type in _TIME_TYPES
    single = _time(v, dot_ok)
    if single:
        return single
    parts = re.split(r"\s*[-–—]\s*", v)
    if len(parts) == 2:
        a, b = _time(parts[0], dot_ok), _time(parts[1], dot_ok)
        if a and b:
            return f"{a}-{b}"
    return v


def scope_key(location_id: str | None, condition_ids: list[str] | tuple[str, ...] = ()) -> str:
    return "|".join([location_id or COMPANY_WIDE, *sorted(set(condition_ids))])


def fact_id(subject_id: str, attribute: str, scope: str, value: str, kind: str,
            value_type: str | None = None, revision: int = 1) -> str:
    """`revision` > 1 only when the same value comes back after its earlier fact ended or was disputed."""
    parts = [subject_id, " ".join(attribute.split()).casefold(), scope, normalise_value(value, value_type), kind]
    if revision > 1:
        parts.append(str(revision))
    return "fact:" + hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:20]
