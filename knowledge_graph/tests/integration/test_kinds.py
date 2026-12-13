from datetime import date

import pytest

from kg.graph.models import Source
from kg.ingest.kinds import Kinds
from kg.ingest.resolve import Mention, Resolver
from kg.llm.fake import FakeProvider

pytestmark = pytest.mark.integration


@pytest.fixture
def world(repo, track):
    for name in ("zztestkind", "zztestmapped"):
        repo._run("MATCH (d:KindDecision {name: $n}) DETACH DELETE d", n=name)
    r = Resolver(repo, FakeProvider(json_reply={"decisions": []}), today=lambda: date(2026, 12, 13))
    yield r
    for name in ("zztestkind", "zztestmapped"):
        repo._run("MATCH (d:KindDecision {name: $n}) DETACH DELETE d", n=name)


def test_unknown_kind_is_kept_as_a_pending_proposal_until_approved(world, repo, track):  # T-KIND-05
    src = Source(id="ZZ-KIND", kind="interview_transcript", location="Hamburg", date=date(2026, 5, 6))
    e = world.one(Mention("ZZTestKind Gadget", "ZZTestKind", "A made-up gadget used in the test warehouse"), src)
    track(e.id)
    assert e.kind == "thing" and e.proposed_kind == "zztestkind"
    pending = {p.name: p for p in world.kinds.pending()}
    assert pending["zztestkind"].entities == 1 and pending["zztestkind"].examples == ["ZZTestKind Gadget"]

    assert world.kinds.approve("zztestkind", "test kind") == 1
    got = repo.get_entity(e.id)
    assert got.kind == "zztestkind" and got.proposed_kind is None
    again = Kinds(repo)  # a new resolver run sees the decision
    assert again.normalise("ZZTestKind") == ("zztestkind", None)


def test_mapped_kind_relabels_existing_and_future_entities(world, repo, track):  # T-KIND-06
    src = Source(id="ZZ-KIND", kind="interview_transcript", location="Hamburg", date=date(2026, 5, 6))
    first = world.one(Mention("ZZTestMapped Alpha", "zztestmapped", "A made-up order class for the test"), src)
    track(first.id)
    world.kinds.map_to("zztestmapped", "condition")
    assert repo.get_entity(first.id).kind == "condition"
    second = world.one(Mention("ZZTestMapped Beta", "zztestmapped", "Another made-up order class"), src)
    track(second.id)
    assert second.kind == "condition" and second.proposed_kind is None


def test_a_later_mention_with_a_real_kind_upgrades_a_thing(world, repo, track):  # T-KIND-07
    src = Source(id="ZZ-KIND", kind="interview_transcript", location="Hamburg", date=date(2026, 5, 6))
    e = world.one(Mention("ZZTestKind Slot", "zztestkind", "A made-up booking slot used in the test"), src)
    track(e.id)
    got = world.one(Mention("ZZTestKind Slot", "condition"), src)
    assert got.id == e.id and got.kind == "condition" and got.proposed_kind is None
