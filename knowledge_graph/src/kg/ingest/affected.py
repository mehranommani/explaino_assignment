"""What a change touches: for every fact that was replaced or ended, find the facts, steps, roles
and places linked to it. It only follows links in the graph. No model, no company words."""

from dataclasses import dataclass

from kg.graph.models import Fact
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import Node, Rel

DEPTH = 3  # how far a dependency chain is followed


@dataclass(frozen=True)
class Affected:
    id: str
    node: Node  # Fact or Entity
    label: str  # the fact's statement, or the entity's name
    because_of: str


def _step_neighbours(repo: GraphRepository, subject_id: str) -> list[tuple[str, str]]:
    """The steps right before and after this one in the process it belongs to, as (id, 'before'|'after')."""
    out = []
    for parent in repo.traverse(Node.ENTITY, subject_id, Rel.PART_OF, "out"):
        mine = parent["rel"].get("order")
        siblings = [(s["rel"].get("order"), s["id"]) for s in repo.traverse(Node.ENTITY, parent["id"], Rel.PART_OF, "in")
                    if s["label"] == Node.ENTITY and s["rel"].get("order") is not None]
        if mine is None or not siblings:
            continue
        before = max(((o, i) for o, i in siblings if o < mine), default=None)
        after = min(((o, i) for o, i in siblings if o > mine), default=None)
        out += [(i, w) for i, w in ((before and before[1], "before"), (after and after[1], "after")) if i]
    return out


def _dependents(repo: GraphRepository, fact: Fact) -> list[tuple[Node, str]]:
    """Facts and entities that depend on this fact or on the thing it is about."""
    found = repo.traverse(Node.FACT, fact.id, Rel.DEPENDS_ON, "in")
    if fact.subject_id:
        found += repo.traverse(Node.ENTITY, fact.subject_id, Rel.DEPENDS_ON, "in")
    return [(Node(n["label"]), n["id"]) for n in found]


def find_affected(repo: GraphRepository, changed: list[tuple[Fact, str]], exclude: set[str]) -> list[Affected]:
    """changed: (fact, what happened to it, e.g. "was superseded"). exclude: ids the report already
    names (facts closed or written by this source)."""
    found: dict[str, Affected] = {}

    def add(node: Node, node_id: str, because: str) -> bool:
        if node_id in exclude or node_id in found:
            return False
        item = repo.get_fact(node_id) if node == Node.FACT else repo.get_entity(node_id)
        if item is None:
            return False
        found[node_id] = Affected(node_id, node, item.statement if node == Node.FACT else item.name, because)
        return True

    for fact, what in changed:
        about = repo.get_entity(fact.subject_id)
        name = about.name if about else fact.subject_id
        whose = f"whose fact '{fact.statement}' {what}"
        frontier = [fact]
        for _ in range(DEPTH):
            following: list[Fact] = []
            for f in frontier:
                why = (f"depends on '{f.statement}', which {what}" if f is fact else
                       f"depends on '{f.statement}', which is affected by the change to '{fact.statement}'")
                for node, node_id in _dependents(repo, f):
                    if add(node, node_id, why) and node == Node.FACT:
                        following.append(repo.get_fact(node_id))
            frontier = following
        for n in repo.traverse(Node.ENTITY, fact.subject_id, Rel.PART_OF, "in"):
            add(Node.ENTITY, n["id"], f"is part of '{name}', {whose}")
        for step_id, where in _step_neighbours(repo, fact.subject_id):
            add(Node.ENTITY, step_id, f"is the step {where} '{name}', {whose}")
        for n in repo.traverse(Node.ENTITY, fact.subject_id, Rel.OWNED_BY, "out"):
            add(Node.ENTITY, n["id"], f"is responsible for '{name}', {whose}")
        for n in repo.traverse(Node.FACT, fact.id, Rel.APPLIES_AT, "out"):
            add(Node.ENTITY, n["id"], f"is where '{fact.statement}' {what}")
    return list(found.values())
