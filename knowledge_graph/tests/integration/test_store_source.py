import pytest

from kg.ingest.parse import from_json
from kg.ingest.store import StoreOutcome, store_source

pytestmark = pytest.mark.integration


def parsed(sid, content="Hello.", **meta):
    return from_json({"id": sid, "kind": "process_document", "date": "2026-06-01", "content": content, **meta})


def test_same_source_twice_is_skipped_by_hash(repo, track):  # T-ING-18 (source part)
    track("ZZ-TEST-S1")
    assert store_source(repo, parsed("ZZ-TEST-S1")) is StoreOutcome.NEW
    first = repo.get_source("ZZ-TEST-S1").ingested_on
    assert store_source(repo, parsed("ZZ-TEST-S1")) is StoreOutcome.UNCHANGED
    assert repo.get_source("ZZ-TEST-S1").ingested_on == first


def test_changed_content_or_metadata_is_stored_again(repo, track):
    track("ZZ-TEST-S2")
    store_source(repo, parsed("ZZ-TEST-S2", visible_to="all employees"))
    assert store_source(repo, parsed("ZZ-TEST-S2", content="Changed.", visible_to="all employees")) is StoreOutcome.CHANGED
    assert store_source(repo, parsed("ZZ-TEST-S2", content="Changed.", visible_to="Process Office")) is StoreOutcome.CHANGED
    assert repo.get_source("ZZ-TEST-S2").visible_to == ["Process Office"]


def test_replaces_link_is_made_in_either_order_of_arrival(repo, track):
    for sid in ("ZZ-TEST-OLD", "ZZ-TEST-NEW", "ZZ-TEST-NEW2", "ZZ-TEST-OLD2"):
        track(sid)
    store_source(repo, parsed("ZZ-TEST-OLD"))
    store_source(repo, parsed("ZZ-TEST-NEW", replaces="ZZ-TEST-OLD"))
    assert [n["id"] for n in repo.traverse("Source", "ZZ-TEST-NEW", "REPLACES")] == ["ZZ-TEST-OLD"]
    store_source(repo, parsed("ZZ-TEST-NEW2", replaces="ZZ-TEST-OLD2"))  # replaced source arrives later
    assert repo.traverse("Source", "ZZ-TEST-NEW2", "REPLACES") == []
    store_source(repo, parsed("ZZ-TEST-OLD2"))
    assert [n["id"] for n in repo.traverse("Source", "ZZ-TEST-NEW2", "REPLACES")] == ["ZZ-TEST-OLD2"]


def test_extra_metadata_and_dropped_round_trip(repo, track):
    track("ZZ-TEST-S3")
    store_source(repo, from_json({"id": "ZZ-TEST-S3", "kind": "email", "content": "Hi", "subject": "Freeze"}))
    assert repo.get_source("ZZ-TEST-S3").extra == {"subject": "Freeze"}
