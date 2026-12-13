"""Store the Source node (idempotent by content hash) and link replaced versions."""

from datetime import UTC, datetime
from enum import StrEnum

from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import Node, Rel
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
        repo.relate(Node.SOURCE, source.id, Rel.REPLACES, Node.SOURCE, source.replaces)
    for newer in repo.source_ids_replacing(source.id):
        repo.relate(Node.SOURCE, newer, Rel.REPLACES, Node.SOURCE, source.id)
    return StoreOutcome.CHANGED if existing else StoreOutcome.NEW
