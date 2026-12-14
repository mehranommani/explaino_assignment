"""The permission filter on facts written by the real pipeline (extraction scripted): audiences become
links, roles belong to departments, and each reader sees only their part. Names are made up."""

import pytest

from kg.permissions import filter_facts, resolve_reader
from tests.helpers import gated
from tests.integration.scripted import P, freeze

pytestmark = pytest.mark.integration
PLANNER = f"{P}Planner ({P}Office)"
LANE = gated(subject_name=P + "Dock lane", subject_kind="step", attribute="lane", value="3",
             statement="Trucks use lane 3", value_type="number")


@pytest.fixture
def world(run, repo):
    run("ZZ-TEST-RESTRICTED", [freeze("17:30"), LANE], date="2026-05-01", author=P + "Pia", role=PLANNER,
        visible_to=[f"{P}Office"])
    run("ZZ-TEST-OPEN", [freeze("17:30")], date="2026-05-02", author=P + "Pia", role=PLANNER, visible_to=["all employees"])
    run("ZZ-TEST-DRIVER", [gated(subject_name=P + "Fuel card", subject_kind="thing", attribute="owner", value="x",
                                 statement="The fuel card is with the driver", statement_type="practice")],
        date="2026-05-03", author=P + "Dora", role=P + "Driver", visible_to=["all employees"])
    facts = repo.facts_about_subject("ent:step:zz-test-tour-freeze") + repo.facts_about_subject("ent:step:zz-test-dock-lane")
    return repo, facts


def shown(repo, facts, role):
    return {v.fact.attribute: v for v in filter_facts(repo, facts, resolve_reader(repo, role))}


def test_a_department_member_sees_both_sources_and_a_driver_only_the_open_one(world):  # T-PERM-07, T-PERM-09
    repo, facts = world
    planner, driver = shown(repo, facts, P + "Planner"), shown(repo, facts, P + "Driver")
    assert {s.source_id for s in planner["freeze time"].sources} == {"ZZ-TEST-RESTRICTED", "ZZ-TEST-OPEN"}
    assert "lane" in planner and "lane" not in driver
    assert [s.source_id for s in driver["freeze time"].sources] == ["ZZ-TEST-OPEN"]


def test_what_the_hidden_source_stated_is_not_shown_to_the_driver(world):
    repo, facts = world
    seen = shown(repo, facts, P + "Driver")["freeze time"].fact
    assert (seen.origin_source, seen.authority, seen.stated_by_person, seen.visible_to) == (None, "", None, [])
    assert shown(repo, facts, P + "Planner")["freeze time"].fact.origin_source == "ZZ-TEST-RESTRICTED"


def test_an_unknown_role_sees_nothing_at_all(world):  # T-PERM-10
    repo, facts = world
    assert not resolve_reader(repo, P + "Customer").known
    assert shown(repo, facts, P + "Customer") == {}


def test_the_reader_location_changes_nothing(world):  # T-PERM-11, T-PERM-12
    repo, facts = world
    names = {loc: {v.fact.id for v in filter_facts(repo, facts, resolve_reader(repo, P + "Planner", loc))}
             for loc in ("Berlin", "Frankfurt", None)}
    assert names["Berlin"] == names["Frankfurt"] == names[None] and names[None]
