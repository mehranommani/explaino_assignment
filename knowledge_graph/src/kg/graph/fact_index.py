"""Keeps one embedding per fact sentence, so a question can find facts by meaning whatever the entity is called."""

from collections.abc import Callable

from kg.graph.repository import GraphRepository

BATCH = 200


def embed_missing_facts(repo: GraphRepository, embed_fn: Callable[[list[str]], list[list[float]]]) -> int:
    """Embeds the facts that have no vector yet (new ones, or all of them on a graph from before the index)."""
    done = 0
    while todo := repo.facts_missing_embedding(BATCH):
        repo.set_fact_embeddings(list(zip([i for i, _ in todo], embed_fn([s for _, s in todo]), strict=True)))
        done += len(todo)
    return done
