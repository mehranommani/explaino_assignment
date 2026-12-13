"""Store the Source node (idempotent by content hash) and link replaced versions."""

from datetime import UTC, datetime
from enum import StrEnum

from kg.graph.repository import GraphRepository
from kg.ingest.parse import ParsedSource


class StoreOutcome(StrEnum):
    NEW = "new"
    UNCHANGED = "unchanged"  # same id and same hash: nothing to do
    CHANGED = "changed"  # same id, different content or metadata


def store_source(repo: GraphRepository, parsed: ParsedSource) -> StoreOutcome:
    source = parsed.source
    existing = repo.get_source(source.id)
    if existing and existing.content_hash == source.content_hash:
        return StoreOutcome.UNCHANGED
    source.ingested_on = datetime.now(UTC)
    repo.upsert_source(source)
    # Either order of arrival: this one replaces an earlier source, or a later one replaces this.
    if source.replaces and repo.get_source(source.replaces):
        repo.relate("Source", source.id, "REPLACES", "Source", source.replaces)
    for newer in repo.source_ids_replacing(source.id):
        repo.relate("Source", newer, "REPLACES", "Source", source.id)
    return StoreOutcome.CHANGED if existing else StoreOutcome.NEW
