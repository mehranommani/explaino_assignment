"""Name handling shared by entity resolution: keys, kinds, "Role (Group)" and "Name (Role)" forms."""

import re

from kg.graph.ids import slug

STRICT_KINDS = {"location", "role", "person", "group"}  # never merged with another kind
ALL_EMPLOYEES = "all employees"
ROLE_ATTRIBUTES = {"role", "has role", "position", "job title", "title", "function", "job"}
COMPANY_WIDE_WORDS = {"", "company-wide", "company wide", "companywide", "all locations", "everywhere", "all sites"}
_TITLES = {"dr", "prof", "herr", "frau", "mr", "mrs", "ms"}
_PAREN = re.compile(r"^(.*?)\s*\((.*)\)\s*$")


def name_key(name: str) -> str:
    """Lookup key: transliterated, lower-cased, titles removed ("Dr. Ingrid Hallvorsen" == "Ingrid Hallvorsen")."""
    parts = slug(name).split("-")
    while len(parts) > 1 and parts[0] in _TITLES:
        parts.pop(0)
    return "-".join(p for p in parts if p)


def kind_slug(kind: str) -> str:
    return slug(kind).replace("-", "_") or "thing"


def compatible(a: str, b: str) -> bool:
    """Roles, persons, locations and groups keep their kind; any other two kinds may be the same thing
    (a step and a process are often named alike)."""
    a, b = kind_slug(a), kind_slug(b)
    return a == b or not ({a, b} & STRICT_KINDS)


def is_company_wide(where: str | None) -> bool:
    return (where or "").strip().casefold() in COMPANY_WIDE_WORDS


def split_role(text: str) -> tuple[str, str | None]:
    """"Process Manager (Process Office)" -> role and the department it belongs to."""
    m = _PAREN.match(text.strip())
    if not m or not m[1].strip():
        return " ".join(text.split()), None
    return " ".join(m[1].split()), " ".join(m[2].split()) or None


def split_person(text: str) -> tuple[str, str | None]:
    """"Dr. Ingrid Hallvorsen (Head of Logistics)" -> name and role."""
    return split_role(text)


def normalise_attribute(attribute: str) -> str:
    return " ".join(attribute.replace("_", " ").replace("-", " ").casefold().split())


def attribute_tokens(attribute: str) -> frozenset[str]:
    """Order-free words, so "time of freeze" equals "freeze time"."""
    return frozenset(w for w in normalise_attribute(attribute).split() if w not in {"of", "the", "a", "for"})
