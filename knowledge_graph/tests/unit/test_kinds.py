import pytest

from kg.ingest.gate import Gate
from kg.ingest.kinds import FIXED, Kinds
from kg.graph.models import Source
from kg.ingest.schemas import ChunkExtraction
from tests.helpers import claim


class StubRepo:
    def __init__(self, decisions=()):
        self.decisions = list(decisions)
        self.applied = []

    def kind_decisions(self):
        return self.decisions

    def decide_kind(self, name, target, definition):
        self.decisions = [d for d in self.decisions if d["name"] != name] + [
            {"name": name, "target": target, "definition": definition}]

    def apply_kind(self, name, target):
        self.applied.append((name, target))
        return 3


def test_fixed_kinds_are_kept_and_unknown_kinds_become_proposals():  # T-KIND-01
    k = Kinds(StubRepo())
    assert k.normalise("Role") == ("role", None)
    assert k.normalise("condition") == ("condition", None)
    assert k.normalise("System") == ("thing", "system")
    assert k.normalise("order type") == ("thing", "order_type")


def test_approved_kind_is_allowed_and_a_mapped_kind_points_to_another():  # T-KIND-02
    repo = StubRepo()
    k = Kinds(repo)
    assert k.approve("system", "software the company uses") == 3
    assert k.normalise("system") == ("system", None) and k.allowed()["system"] == "software the company uses"
    k.map_to("order_type", "condition")
    assert k.normalise("Order type") == ("condition", None)
    assert "order_type" not in k.allowed()
    assert repo.applied == [("system", "system"), ("order_type", "condition")]


def test_fixed_kinds_cannot_be_redefined_and_mapping_needs_a_known_target():  # T-KIND-03
    k = Kinds(StubRepo())
    with pytest.raises(ValueError):
        k.approve("person")
    with pytest.raises(ValueError):
        k.map_to("system", "no_such_kind")


def test_the_fixed_seed_has_the_core_and_generic_kinds():
    assert {"person", "role", "group", "location", "process", "step", "decision_note", "change_request",
            "rule_class", "condition", "thing"} == set(FIXED)


def test_gate_anchors_fixed_and_approved_kinds_only():  # T-KIND-04
    text = "The TMS shows orders. Orders close at 15:00."
    src = Source(id="D", kind="process_document", content=text)
    ext = ChunkExtraction(claims=[claim(subject_name="TMS", subject_kind="system", passage="The TMS shows orders."),
                                  claim(subject_name="Order cut-off", subject_kind="thing",
                                        passage="Orders close at 15:00.")], entities=[], relations=[])
    kept, _, _, dropped = Gate(src).apply(ext, 0)
    assert [c.subject_name for c in kept] == ["Order cut-off"] and dropped[0].type == "unanchored"
    kept, _, _, dropped = Gate(src, {"system"}).apply(ext, 0)
    assert len(kept) == 2 and dropped == []
