"""Reads and writes the three node types and their relationships. No business rules here."""

import json
from contextlib import contextmanager
from typing import Any

from neo4j import Driver

from kg.graph.models import Entity, Fact, Source

MODELS = {"Entity": Entity, "Fact": Fact, "Source": Source}

# (from label, to label) -> allowed relationship types, as in data-model.md.
RELATIONSHIPS: dict[tuple[str, str], set[str]] = {
    ("Fact", "Entity"): {"ABOUT", "APPLIES_AT", "APPLIES_TO", "BASED_ON", "DEPENDS_ON"},
    ("Fact", "Source"): {"STATED_IN"},
    ("Fact", "Fact"): {"REPLACES", "EXCEPTION_TO", "CONFLICTS_WITH", "DEVIATES_FROM", "DEPENDS_ON"},
    ("Entity", "Entity"): {"PART_OF", "OWNED_BY", "APPLIES_AT", "HAS_ROLE", "MEMBER_OF", "DEPENDS_ON"},
    ("Source", "Source"): {"REPLACES"},
    ("Source", "Entity"): {"VISIBLE_TO"},
}


# Neo4j properties cannot hold maps or lists of maps, so these are stored as JSON text.
JSON_FIELDS = {"dropped": "[]", "extra": "{}"}


class GraphError(RuntimeError):
    pass


def _native(value: Any) -> Any:
    if hasattr(value, "to_native"):
        return value.to_native()
    if isinstance(value, list):
        return [_native(v) for v in value]
    return value


def _props(node: dict) -> dict:
    out = {k: _native(v) for k, v in node.items()}
    for name, empty in JSON_FIELDS.items():
        if name in out:
            out[name] = json.loads(out[name] or empty)
    return out


class GraphRepository:
    def __init__(self, driver: Driver | None = None, runner: Any = None):
        self._driver = driver
        self._runner = runner  # an open transaction, set by transaction()

    def _run(self, query: str, **params: Any) -> list[dict]:
        if self._runner is not None:
            return self._runner.run(query, params).data()
        with self._driver.session() as session:
            return session.run(query, params).data()

    @contextmanager
    def transaction(self):
        """All writes inside the block commit together or not at all."""
        with self._driver.session() as session, session.begin_transaction() as tx:
            yield GraphRepository(runner=tx)
            tx.commit()

    def _upsert(self, label: str, node: Entity | Fact | Source, create_only: tuple[str, ...] = ()) -> None:
        props = node.model_dump()
        if isinstance(node, Source):
            for name in JSON_FIELDS:
                props[name] = json.dumps(props[name], ensure_ascii=False)
        once = {k: props.pop(k) for k in create_only}
        self._run(
            f"MERGE (n:{label} {{id: $id}}) ON CREATE SET n += $once SET n += $props",
            id=node.id, once=once, props=props,
        )

    def upsert_entity(self, entity: Entity) -> None:
        self._upsert("Entity", entity, create_only=("created_at", "created_by_source"))

    def upsert_fact(self, fact: Fact) -> None:
        self._upsert("Fact", fact)

    def upsert_source(self, source: Source) -> None:
        self._upsert("Source", source)

    def _get(self, label: str, node_id: str):
        rows = self._run(f"MATCH (n:{label} {{id: $id}}) RETURN n", id=node_id)
        return MODELS[label](**_props(rows[0]["n"])) if rows else None

    def get_entity(self, node_id: str) -> Entity | None:
        return self._get("Entity", node_id)

    def get_fact(self, node_id: str) -> Fact | None:
        return self._get("Fact", node_id)

    def get_source(self, node_id: str) -> Source | None:
        return self._get("Source", node_id)

    def source_ids_replacing(self, target_id: str) -> list[str]:
        rows = self._run("MATCH (s:Source {replaces: $id}) RETURN s.id AS id ORDER BY id", id=target_id)
        return [r["id"] for r in rows]

    def relate(self, from_label: str, from_id: str, rel: str, to_label: str, to_id: str, **props: Any) -> None:
        if rel not in RELATIONSHIPS.get((from_label, to_label), set()):
            raise GraphError(f"{from_label} -[{rel}]-> {to_label} is not in the data model")
        rows = self._run(
            f"MATCH (a:{from_label} {{id: $a}}), (b:{to_label} {{id: $b}}) "
            f"MERGE (a)-[r:{rel}]->(b) SET r += $props RETURN count(r) AS n",
            a=from_id, b=to_id, props=props,
        )
        if not rows or rows[0]["n"] == 0:
            raise GraphError(f"cannot relate {from_id} to {to_id}: a node is missing")

    def traverse(self, label: str, node_id: str, rel: str, direction: str = "out") -> list[dict]:
        """Neighbours over one relationship type. direction "in" reads it backwards,
        e.g. REPLACES in = "replaced by", DEPENDS_ON in = "affects"."""
        if direction not in ("out", "in"):
            raise GraphError("direction must be 'out' or 'in'")
        if not any(rel in types for types in RELATIONSHIPS.values()):
            raise GraphError(f"unknown relationship {rel}")
        pattern = f"-[r:{rel}]->" if direction == "out" else f"<-[r:{rel}]-"
        rows = self._run(
            f"MATCH (a:{label} {{id: $id}}){pattern}(b) "
            "RETURN labels(b)[0] AS label, b.id AS id, properties(r) AS rel ORDER BY b.id",
            id=node_id,
        )
        return [{"label": r["label"], "id": r["id"], "rel": _props(r["rel"])} for r in rows]

    def read(self, label: str, node_id: str) -> dict | None:
        """The node with every relationship in both directions."""
        node = self._get(label, node_id)
        if node is None:
            return None
        out = self._run(
            f"MATCH (a:{label} {{id: $id}})-[r]->(b) RETURN type(r) AS type, properties(r) AS rel, "
            "labels(b)[0] AS label, b.id AS id ORDER BY type, id", id=node_id)
        inc = self._run(
            f"MATCH (a:{label} {{id: $id}})<-[r]-(b) RETURN type(r) AS type, properties(r) AS rel, "
            "labels(b)[0] AS label, b.id AS id ORDER BY type, id", id=node_id)
        return {"node": node, "out": [self._edge(r) for r in out], "in": [self._edge(r) for r in inc]}

    @staticmethod
    def _edge(row: dict) -> dict:
        return {**row, "rel": _props(row["rel"])}
