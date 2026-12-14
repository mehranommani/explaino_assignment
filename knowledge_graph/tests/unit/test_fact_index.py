"""The fact embeddings that let a question find facts by meaning."""

from kg.graph.fact_index import BATCH, embed_missing_facts


class Repo:
    def __init__(self, n):
        self.todo = {f"f{i}": f"sentence {i}" for i in range(n)}
        self.done = {}

    def facts_missing_embedding(self, limit):
        return list(self.todo.items())[:limit]

    def set_fact_embeddings(self, items):
        for fid, vec in items:
            self.done[fid] = vec
            self.todo.pop(fid)


def test_every_fact_without_a_vector_gets_one_in_batches_and_a_second_run_does_nothing():  # T-QRY-16
    repo = Repo(BATCH + 5)
    assert embed_missing_facts(repo, lambda texts: [[float(len(t))] for t in texts]) == BATCH + 5
    assert len(repo.done) == BATCH + 5 and repo.done["f3"] == [float(len("sentence 3"))]
    assert embed_missing_facts(repo, lambda texts: []) == 0
