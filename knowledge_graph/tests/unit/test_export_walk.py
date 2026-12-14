"""Looking up entities, walking one relationship and reading a fact's history as a reader (the MCP tools stand on
these), on the in-memory company of test_export.py: what only the secret source stated must not show up."""

import pytest

from kg.export.service import Exporter, NotFound
from tests.unit.test_export import DRIVER, FREEZE, SECRET, Repo

HEAD, TRUCK = "Head", "Truck Driver"


@pytest.fixture
def ex():
    return Exporter(Repo(), ["Head"])


def walk(ex, role, from_id, rel, direction="out"):
    out = ex.traverse(role, None, from_id, rel, direction)
    assert out.count == len(out.neighbours)
    return {n.id for n in out.neighbours}


def test_a_driver_follows_only_edges_between_things_a_driver_may_see(ex):  # T-PERM-08
    assert walk(ex, TRUCK, "f-open", "CONFLICTS_WITH") == {"f-mixed"}
    assert walk(ex, HEAD, "f-open", "CONFLICTS_WITH") == {"f-mixed", "f-secret"}


def test_in_reads_the_edge_backwards_and_both_joins_the_two_ways(ex):
    assert walk(ex, TRUCK, "f-old", "REPLACES", "in") == {"f-open"}
    assert walk(ex, TRUCK, "f-open", "REPLACES") == {"f-old"}
    assert walk(ex, TRUCK, "f-open", "REPLACES", "in") == set()
    assert walk(ex, TRUCK, "f-old", "REPLACES", "both") == {"f-open"}


def test_a_neighbour_carries_its_entity_or_fact_and_the_edge(ex):
    (n,) = ex.traverse(TRUCK, None, "f-open", "replaces").neighbours
    assert n.fact.id == "f-old" and n.entity is None and n.relationship.type == "REPLACES" and n.label == "Fact"
    (m,) = ex.traverse(TRUCK, None, SECRET, "PART_OF").neighbours
    assert m.entity.id == FREEZE and m.fact is None


def test_a_node_the_reader_may_not_see_is_not_found_and_so_is_a_made_up_relationship(ex):  # T-PERM-08
    with pytest.raises(NotFound, match="nothing visible"):
        ex.traverse(TRUCK, None, "f-secret", "ABOUT")
    assert ex.traverse(HEAD, None, "f-secret", "ABOUT").count == 1
    with pytest.raises(NotFound, match="unknown relationship"):
        ex.traverse(TRUCK, None, "f-open", "LIKES")
    with pytest.raises(NotFound, match="direction"):
        ex.traverse(TRUCK, None, "f-open", "REPLACES", "sideways")


def test_history_is_the_line_of_values_oldest_first_and_what_it_conflicts_with(ex):
    h = ex.history(TRUCK, None, "f-open")
    assert [f.id for f in h.facts] == ["f-old", "f-open"]
    assert [(r.type, r.from_id, r.to_id) for r in h.relationships] == [("REPLACES", "f-open", "f-old")]
    assert [n.id for n in h.related] == ["f-mixed"]
    assert [f.id for f in ex.history(TRUCK, None, "f-old").facts] == ["f-old", "f-open"]
    assert {n.id for n in ex.history(HEAD, None, "f-open").related} == {"f-mixed", "f-secret"}


def test_the_history_of_a_hidden_fact_is_not_found_for_a_driver(ex):  # T-PERM-08
    with pytest.raises(NotFound, match="no fact"):
        ex.history(TRUCK, None, "f-secret")
    assert [f.id for f in ex.history(HEAD, None, "f-secret").facts] == ["f-secret"]


def test_entities_are_found_by_name_or_alias_exact_first_and_a_hidden_source_keeps_its_description_back(ex):
    assert [e.id for e in ex.entities(TRUCK, None, name="freeze").entities] == [FREEZE]
    assert [e.id for e in ex.entities(TRUCK, None, name="driver").entities] == [DRIVER]
    secret = ex.entities(TRUCK, None, name="secret plan").entities[0]
    assert secret.id == SECRET and secret.description == "" and secret.created_by_source is None
    assert ex.entities(HEAD, None, name="secret plan").entities[0].description
    assert ex.entities(TRUCK, None, entity_id=FREEZE).entities[0].description == "when the plan is frozen"
    with pytest.raises(NotFound):
        ex.entities(TRUCK, None, entity_id="ent:step:none")
    with pytest.raises(NotFound, match="name or an id"):
        ex.entities(TRUCK, None, name=" ")


def test_a_reader_who_is_no_role_of_the_company_gets_nothing_from_any_of_them(ex):  # T-PERM-07
    assert ex.entities("Stranger", None, name="freeze").count == 0
    assert ex.traverse("Stranger", None, "f-open", "REPLACES").count == 0
    assert ex.history("Stranger", None, "f-open").facts == []
