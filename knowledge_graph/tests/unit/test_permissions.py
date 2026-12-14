"""The permission filter on an in-memory graph. Roles and sources are made up; the real material has
the same shape (a department listed in visible_to, roles that are members of it)."""

from datetime import date

import pytest

from kg.graph.models import Entity, Fact
from kg.permissions import Reader, filter_facts, resolve_reader

ALL = "ent:group:everyone"
OFFICE = "ent:group:back-office"


class Graph:
    def __init__(self):
        self.entities, self.member, self.rows = {}, {}, []

    def role(self, name, groups=(), aliases=(), kind="role"):
        e = Entity(id=f"ent:{kind}:{name.lower().replace(' ', '-')}", kind=kind, name=name, aliases=list(aliases))
        self.entities[e.id] = e
        self.member[e.id] = list(groups)
        return e.id

    def stated(self, fact, source, audience, passage="p", **rel):
        self.rows.append({"fact_id": fact.id, "source_id": source, "title": source, "kind": "interview_transcript",
                          "date": date(2026, 5, 1), "rel": {"passage": passage, **rel}, "audience": list(audience)})

    def find_entities_by_key(self, key):
        return [e for e in self.entities.values() if key in e.keys]

    def group_ids_of(self, entity_id):
        return self.member.get(entity_id, [])

    def fact_sources(self, fact_ids):
        return [r for r in self.rows if r["fact_id"] in fact_ids]


def fact(fid, **kw):
    base = dict(id=fid, kind="rule", statement=f"statement {fid}", attribute="a", value="v", status="valid",
                recorded_on=date(2026, 12, 14), authority="stated by Chief in SRC-B", stated_by_person="Chief Person",
                stated_by_role="Chief", visible_to=["Chief", "Office"], origin_source="SRC-B")
    return Fact(**{**base, **kw})


@pytest.fixture
def g():
    g = Graph()
    g.role("Everyone", kind="group")
    g.entities[OFFICE] = Entity(id=OFFICE, kind="group", name="Back office")
    g.member[OFFICE] = [ALL]
    g.chief = g.role("Chief", [ALL])
    g.planner = g.role("Planner", [OFFICE, ALL])
    g.driver = g.role("Truck Driver", [ALL], aliases=["Driver"])
    g.keeper = g.role("Keeper", [ALL])
    return g


def see(g, role, facts, location=None):
    return {v.fact.id for v in filter_facts(g, facts, resolve_reader(g, role, location))}


def test_a_member_of_a_listed_department_sees_the_source(g):  # T-PERM-07
    f = fact("f1")
    g.stated(f, "SRC-A", [g.chief])
    g.stated(f, "SRC-B", [OFFICE, g.chief])
    shown = filter_facts(g, [f], resolve_reader(g, "Planner"))
    assert [s.source_id for s in shown[0].sources] == ["SRC-B"]


def test_an_alias_resolves_to_the_role_and_a_fact_only_in_a_restricted_source_is_hidden(g):  # T-PERM-09
    f = fact("f1")
    g.stated(f, "SRC-B", [OFFICE, g.chief])
    assert resolve_reader(g, "Driver").role_id == g.driver
    assert see(g, "Driver", [f]) == set()


def test_an_unknown_role_sees_nothing_even_in_sources_for_everyone(g):  # T-PERM-10
    f = fact("f1")
    g.stated(f, "SRC-A", [ALL])
    reader = resolve_reader(g, "Customer")
    assert not reader.known and filter_facts(g, [f], reader) == []
    assert see(g, "Truck Driver", [f]) == {"f1"}


def test_a_role_listed_by_name_sees_it_at_every_location_and_others_do_not(g):  # T-PERM-11, T-PERM-12, T-PERM-13
    only_a, only_b = fact("fa"), fact("fb")
    g.stated(only_a, "SRC-A", [g.planner, g.keeper])
    g.stated(only_b, "SRC-B", [g.chief, OFFICE])
    assert see(g, "Planner", [only_a], "Berlin") == see(g, "Planner", [only_a], "Munich") == {"fa"}
    assert see(g, "Keeper", [only_a, only_b], "Frankfurt") == {"fa"}
    assert see(g, "Keeper", [only_a, only_b], "Hamburg") == {"fa"}


def test_a_fact_with_a_visible_and_a_hidden_source_shows_only_the_visible_one(g):
    f = fact("f1")
    g.stated(f, "SRC-A", [ALL], passage="open passage")
    g.stated(f, "SRC-B", [OFFICE], passage="restricted passage")
    shown = filter_facts(g, [f], resolve_reader(g, "Truck Driver"))[0]
    assert [(s.source_id, s.passage) for s in shown.sources] == [("SRC-A", "open passage")]
    assert "restricted" not in repr(shown) and "SRC-B" not in repr(shown)


def test_what_came_from_a_hidden_source_is_blanked(g):
    f = fact("f1")
    g.stated(f, "SRC-A", [ALL])
    g.stated(f, "SRC-B", [OFFICE])
    driver = filter_facts(g, [f], resolve_reader(g, "Truck Driver"))[0].fact
    assert (driver.authority, driver.stated_by_person, driver.stated_by_role, driver.visible_to) == ("", None, None, [])
    planner = filter_facts(g, [f], resolve_reader(g, "Planner"))[0].fact
    assert "SRC-B" in planner.authority and planner.stated_by_person == "Chief Person" and planner.visible_to == []


def test_a_source_nobody_is_listed_for_is_invisible_to_everyone(g):
    f = fact("f1")
    g.stated(f, "SRC-A", [])
    assert see(g, "Chief", [f]) == set()


def test_ambiguous_or_missing_roles_get_no_access(g):
    g.role("Twin", [ALL])
    g.entities["ent:role:twin-2"] = Entity(id="ent:role:twin-2", kind="role", name="Twin")
    assert not resolve_reader(g, "Twin").known and not resolve_reader(g, "").known
    assert resolve_reader(g, "Planner", "Berlin") == Reader("Planner", "Berlin", g.planner, frozenset({g.planner, OFFICE, ALL}))


def test_the_filter_keeps_order_and_drops_facts_without_any_source(g):
    a, b, c = fact("a"), fact("b"), fact("c")
    g.stated(a, "SRC-A", [ALL])
    g.stated(c, "SRC-A", [ALL])
    assert [v.fact.id for v in filter_facts(g, [c, b, a], resolve_reader(g, "Chief"))] == ["c", "a"]


def test_no_read_path_reads_facts_without_the_filter():  # T-PERM-15
    """Query, export and MCP code (anything outside graph/ and ingest/) that reads facts must use filter_facts."""
    import re
    from pathlib import Path

    reads = re.compile(r"\b(?:repo|graph|tx|repository)\.(facts_about|facts_about_subject|facts_by_subjects|facts_scoped_to"
                       r"|all_facts|all_relationships|get_fact|read|traverse|fact_sources|proposed_by_ref)\(")
    root = Path(__file__).parents[2] / "src" / "kg"
    offenders = [str(p.relative_to(root)) for p in root.rglob("*.py")
                 if p.parent.name not in ("graph", "ingest") and p.name != "permissions.py"
                 and reads.search(p.read_text(encoding="utf-8")) and "filter_facts" not in p.read_text(encoding="utf-8")]
    assert offenders == []


def test_a_roles_own_name_beats_another_role_that_lists_it_as_an_alias(g):  # T-PERM-20
    g.role("dispatcher", [ALL], aliases=["Transport Dispatcher"])
    twin = g.role("Transport Dispatcher", [ALL])
    assert resolve_reader(g, "Transport Dispatcher").role_id == twin
    g.entities["ent:role:transport-dispatcher-2"] = Entity(id="ent:role:transport-dispatcher-2", kind="role",
                                                           name="Transport Dispatcher")
    assert not resolve_reader(g, "Transport Dispatcher").known  # two with the same own name: still no access
