"""Guards for the single vocabulary (ADR 0015): nothing outside it may spell a label, relationship or status."""

import re
from pathlib import Path

from kg.graph.models import Fact
from kg.graph.repository import RELATIONSHIPS
from kg.graph.vocabulary import FactStatus, Kind, Rel
from kg.ingest.kinds import CORE, FIXED, GENERIC
from kg.ingest.lexicon import (
    COMPANY_WIDE,
    COMPANY_WIDE_WORDS,
    GROUP_WORDS,
    ROLE_ATTRIBUTES,
)
from kg.ingest.names import STRICT_KINDS, is_company_wide
from kg.ingest.prompts import SYSTEM
from kg.ingest.schemas import RelationType, RuleClass

SRC = Path(__file__).parents[2] / "src" / "kg"


def literals(enum):
    return {m.value for m in enum}


def test_every_relationship_the_model_allows_or_the_llm_may_name_is_in_the_vocabulary():  # T-VOC-01
    allowed = {r for types in RELATIONSHIPS.values() for r in types}
    assert allowed == set(Rel)
    assert set(RelationType.__args__) <= literals(Rel)


def test_the_seed_kinds_are_exactly_the_kind_enum():  # T-VOC-02
    assert set(FIXED) == set(Kind) and set(CORE) | set(GENERIC) == set(Kind)
    assert STRICT_KINDS <= set(Kind)


def test_fact_status_is_the_enum_and_stays_a_plain_string_in_the_model():  # T-VOC-03
    f = Fact(id="f", kind="rule", statement="s", attribute="a", value="v", status="valid", recorded_on="2026-01-01")
    assert f.status == FactStatus.VALID and type(f.status) is str


def test_no_module_spells_a_node_label_or_relationship_in_cypher():  # T-VOC-04
    own = {"vocabulary.py"}
    cypher = re.compile(r"-\[\w*:\s*[A-Z_]{3,}\b|\(\w*:(?:Entity|Fact|Source|KindDecision)\b")
    offenders = [f"{p.relative_to(SRC)}:{i}" for p in SRC.rglob("*.py") if p.name not in own
                 for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if cypher.search(line)]
    assert offenders == []


def test_the_prompt_names_every_rule_class_and_the_company_wide_word():  # T-VOC-05
    assert all(f'"{c}"' in SYSTEM for c in RuleClass.__args__ if c != "governance policy")
    assert f'"{COMPANY_WIDE}"' in SYSTEM


def test_language_heuristics_know_german_and_english_words():  # T-VOC-06
    assert all(is_company_wide(w) for w in ("company-wide", "Firmenweit", "überall", "All sites"))
    assert not is_company_wide("Hamburg")
    assert "rolle" in ROLE_ATTRIBUTES and "job title" in ROLE_ATTRIBUTES
    assert GROUP_WORDS.search("Alle Mitarbeiter") and GROUP_WORDS.search("Process Office")
    assert "" in COMPANY_WIDE_WORDS
