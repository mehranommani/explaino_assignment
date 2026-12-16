"""Reads and writes the three node types and their relationships. No business rules here."""

import json
import re
from contextlib import contextmanager
from typing import Any

from neo4j import Driver

from kg.graph.models import Entity, Fact, Source
from kg.graph.vocabulary import FactStatus, Node, Rel

MODELS = {Node.ENTITY: Entity, Node.FACT: Fact, Node.SOURCE: Source}

# (from label, to label) -> allowed relationship types.
RELATIONSHIPS: dict[tuple[Node, Node], set[Rel]] = {
    (Node.FACT, Node.ENTITY): {Rel.ABOUT, Rel.APPLIES_AT, Rel.APPLIES_TO, Rel.BASED_ON, Rel.DEPENDS_ON},
    (Node.FACT, Node.SOURCE): {Rel.STATED_IN},
    (Node.FACT, Node.FACT): {Rel.REPLACES, Rel.EXCEPTION_TO, Rel.CONFLICTS_WITH, Rel.DEVIATES_FROM, Rel.DEPENDS_ON},
    (Node.ENTITY, Node.ENTITY): {Rel.PART_OF, Rel.OWNED_BY, Rel.APPLIES_AT, Rel.HAS_ROLE, Rel.MEMBER_OF, Rel.DEPENDS_ON,
                                   Rel.INSTANCE_OF},
    (Node.SOURCE, Node.SOURCE): {Rel.REPLACES},
    (Node.SOURCE, Node.ENTITY): {Rel.VISIBLE_TO},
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
        return self._get(Node.ENTITY, node_id)

    def get_fact(self, node_id: str) -> Fact | None:
        return self._get(Node.FACT, node_id)

    def get_source(self, node_id: str) -> Source | None:
        return self._get(Node.SOURCE, node_id)

    def find_entities_by_key(self, key: str) -> list[Entity]:
        rows = self._run(f"MATCH (n:{Node.ENTITY}) WHERE $key IN n.keys RETURN n ORDER BY n.id", key=key)
        return [Entity(**_props(r["n"])) for r in rows]

    def fulltext_entities(self, words: list[str], limit: int = 5) -> list[tuple[Entity, float]]:
        """Fuzzy word match on name and aliases (Lucene). Words are escaped, never raw query text."""
        terms = [re.sub(r"[^\w]", "", w) for w in words]
        query = " OR ".join(f"{t}~" for t in terms if len(t) > 2)
        if not query:
            return []
        rows = self._run("CALL db.index.fulltext.queryNodes('entity_names', $q, {limit: $limit}) "
                         "YIELD node, score RETURN node AS n, score", q=query, limit=limit)
        return [(Entity(**_props(r["n"])), r["score"]) for r in rows]

    def similar_entities(self, vector: list[float], limit: int = 5) -> list[tuple[Entity, float]]:
        rows = self._run("CALL db.index.vector.queryNodes('entity_embedding', $limit, $v) "
                         "YIELD node, score RETURN node AS n, score", v=vector, limit=limit)
        return [(Entity(**_props(r["n"])), r["score"]) for r in rows]

    def source_locations(self) -> list[str]:
        """The sites the company's own sources name as theirs (the `location` of a source)."""
        rows = self._run(f"MATCH (s:{Node.SOURCE}) WHERE s.location IS NOT NULL RETURN DISTINCT s.location AS l ORDER BY l")
        return [r["l"] for r in rows]

    def facts_missing_embedding(self, limit: int = 500) -> list[tuple[str, str]]:
        rows = self._run(f"MATCH (f:{Node.FACT}) WHERE f.embedding IS NULL RETURN f.id AS id, f.statement AS s "
                         "ORDER BY f.id LIMIT $limit", limit=limit)
        return [(r["id"], r["s"]) for r in rows]

    def set_fact_embeddings(self, items: list[tuple[str, list[float]]]) -> None:
        self._run(f"UNWIND $rows AS r MATCH (f:{Node.FACT} {{id: r.id}}) SET f.embedding = r.v",
                  rows=[{"id": i, "v": v} for i, v in items])

    def similar_facts(self, vector: list[float], limit: int = 40) -> list[tuple[Fact, float]]:
        """Facts whose sentence is close in meaning to the vector, nearest first. Permissions are the caller's job."""
        rows = self._run("CALL db.index.vector.queryNodes('fact_embedding', $limit, $v) "
                         "YIELD node, score RETURN node AS n, score ORDER BY score DESC", v=vector, limit=limit)
        return [(Fact(**_props(r["n"])), r["score"]) for r in rows]

    def entities_at(self, kind: str, location_id: str, token: str) -> list[Entity]:
        """Entities of a kind linked to a location whose name has `token` as a whole word."""
        rows = self._run(
            f"MATCH (p:{Node.ENTITY} {{kind: $kind}})-[:{Rel.APPLIES_AT}]->(:{Node.ENTITY} {{id: $loc}}) "
            "WHERE any(k IN p.keys WHERE k = $t OR k STARTS WITH $t + '-' OR k ENDS WITH '-' + $t "
            "OR k CONTAINS '-' + $t + '-') RETURN p AS n ORDER BY p.id", kind=kind, loc=location_id, t=token)
        return [Entity(**_props(r["n"])) for r in rows]

    def attributes_of(self, subject_id: str) -> list[str]:
        rows = self._run(f"MATCH (f:{Node.FACT})-[:{Rel.ABOUT}]->(:{Node.ENTITY} {{id: $id}}) "
                         "RETURN DISTINCT f.attribute AS a ORDER BY a", id=subject_id)
        return [r["a"] for r in rows]

    def facts_about(self, entity_id: str, on_date,
                    statuses: tuple[str, ...] = (FactStatus.VALID, FactStatus.SUPERSEDED)) -> list[Fact]:
        """Facts about an entity that held on a date (open ends count as unbounded)."""
        rows = self._run(
            f"MATCH (f:{Node.FACT})-[:{Rel.ABOUT}]->(:{Node.ENTITY} {{id: $id}}) WHERE f.status IN $st "
            "AND (f.valid_from IS NULL OR f.valid_from <= $d) AND (f.valid_to IS NULL OR f.valid_to >= $d) "
            "RETURN f AS n ORDER BY f.id", id=entity_id, st=[str(s) for s in statuses], d=on_date)
        return [Fact(**_props(r["n"])) for r in rows]

    def facts_about_subject(self, subject_id: str) -> list[Fact]:
        rows = self._run(f"MATCH (f:{Node.FACT} {{subject_id: $id}}) RETURN f AS n ORDER BY f.id", id=subject_id)
        return [Fact(**_props(r["n"])) for r in rows]

    def facts_by_subjects(self, subject_ids: list[str]) -> list[Fact]:
        """Every fact about any of these entities, whatever its status or dates."""
        rows = self._run(f"MATCH (f:{Node.FACT}) WHERE f.subject_id IN $ids RETURN f AS n ORDER BY f.id", ids=subject_ids)
        return [Fact(**_props(r["n"])) for r in rows]

    def facts_scoped_to(self, entity_ids: list[str]) -> list[Fact]:
        """Facts whose scope names one of these entities: a location (where) or a condition (for what)."""
        rows = self._run(f"MATCH (f:{Node.FACT})-[:{Rel.APPLIES_AT}|{Rel.APPLIES_TO}]->(e:{Node.ENTITY}) "
                         "WHERE e.id IN $ids RETURN DISTINCT f AS n ORDER BY f.id", ids=entity_ids)
        return [Fact(**_props(r["n"])) for r in rows]

    def all_entities(self) -> list[Entity]:
        rows = self._run(f"MATCH (n:{Node.ENTITY}) RETURN n {{.*, embedding: null}} AS n ORDER BY n.id")
        return [Entity(**_props(r["n"])) for r in rows]

    def all_facts(self) -> list[Fact]:
        """Every fact, unfiltered: callers outside graph/ and ingest/ must pass them through the permission filter."""
        rows = self._run(f"MATCH (f:{Node.FACT}) RETURN f AS n ORDER BY f.id")
        return [Fact(**_props(r["n"])) for r in rows]

    def sources_by_id(self, ids: list[str], with_content: bool = False) -> list[Source]:
        """These sources, without their text unless asked (the text can be long)."""
        rows = self._run(f"MATCH (s:{Node.SOURCE}) WHERE s.id IN $ids "
                         "RETURN s {.*, content: CASE WHEN $content THEN s.content ELSE '' END} AS n ORDER BY s.id",
                         ids=ids, content=with_content)
        return [Source(**_props(r["n"])) for r in rows]

    def source_audiences(self) -> dict[str, list[str]]:
        """source id -> ids of the roles and groups its VISIBLE_TO links name."""
        rows = self._run(f"MATCH (s:{Node.SOURCE}) OPTIONAL MATCH (s)-[:{Rel.VISIBLE_TO}]->(t:{Node.ENTITY}) "
                         "RETURN s.id AS id, collect(t.id) AS audience ORDER BY id")
        return {r["id"]: r["audience"] for r in rows}

    def source_audience_names(self) -> dict[str, list[str]]:
        """source id -> the `visible_to` names as the source gave them."""
        rows = self._run(f"MATCH (s:{Node.SOURCE}) RETURN s.id AS id, coalesce(s.visible_to, []) AS names ORDER BY id")
        return {r["id"]: r["names"] for r in rows}

    def all_relationships(self) -> list[dict]:
        rows = self._run("MATCH (a)-[r]->(b) WHERE a.id IS NOT NULL AND b.id IS NOT NULL "
                         "RETURN type(r) AS type, labels(a)[0] AS from_label, a.id AS from_id, "
                         "labels(b)[0] AS to_label, b.id AS to_id, properties(r) AS rel ORDER BY type, from_id, to_id")
        return [{**r, "rel": _props(r["rel"])} for r in rows]

    def proposed_by_ref(self, refs: list[str]) -> list[Fact]:
        rows = self._run(f"MATCH (f:{Node.FACT}) WHERE f.status = $s AND f.approval_ref IN $refs "
                         "RETURN f AS n ORDER BY f.id", s=str(FactStatus.PROPOSED), refs=refs)
        return [Fact(**_props(r["n"])) for r in rows]

    def close_fact(self, fact_id: str, status: FactStatus, valid_to) -> None:
        """Ends a fact's validity; the fact stays in the graph as history."""
        self._run(f"MATCH (f:{Node.FACT} {{id: $id}}) SET f.status = $s, f.valid_to = $d, f.valid_to_precision = 'day'",
                  id=fact_id, s=str(status), d=valid_to)

    def newest_source_date(self, excluding: str):
        rows = self._run(f"MATCH (s:{Node.SOURCE}) WHERE s.id <> $id AND s.date IS NOT NULL "
                         "RETURN max(s.date) AS d", id=excluding)
        return _native(rows[0]["d"]) if rows else None

    def fact_sources(self, fact_ids: list[str]) -> list[dict]:
        """Every source that states each fact: its passage and who may see the source."""
        rows = self._run(
            f"MATCH (f:{Node.FACT})-[r:{Rel.STATED_IN}]->(s:{Node.SOURCE}) WHERE f.id IN $ids "
            f"OPTIONAL MATCH (s)-[:{Rel.VISIBLE_TO}]->(t:{Node.ENTITY}) "
            "RETURN f.id AS fact_id, s.id AS source_id, s.title AS title, s.kind AS kind, s.date AS date, "
            "properties(r) AS rel, collect(t.id) AS audience ORDER BY fact_id, source_id", ids=fact_ids)
        return [{**r, "rel": _props(r["rel"]), "date": _native(r["date"])} for r in rows]

    def group_ids_of(self, entity_id: str) -> list[str]:
        rows = self._run(f"MATCH (:{Node.ENTITY} {{id: $id}})-[:{Rel.MEMBER_OF}]->(g:{Node.ENTITY}) RETURN g.id AS id",
                         id=entity_id)
        return [r["id"] for r in rows]

    def members_of(self, entity_ids: list[str]) -> list[Entity]:
        """These entities and everything that belongs to one of them through MEMBER_OF, directly or through groups."""
        rows = self._run(f"MATCH (e:{Node.ENTITY})-[:{Rel.MEMBER_OF}*0..]->(t:{Node.ENTITY}) WHERE t.id IN $ids "
                         "RETURN DISTINCT e AS n ORDER BY e.name", ids=entity_ids)
        return [Entity(**_props(r["n"])) for r in rows]

    def kind_decisions(self) -> list[dict]:
        return self._run(f"MATCH (d:{Node.KIND_DECISION}) RETURN d.name AS name, d.target AS target, "
                         "coalesce(d.definition, '') AS definition ORDER BY name")

    def decide_kind(self, name: str, target: str, definition: str) -> None:
        self._run(f"MERGE (d:{Node.KIND_DECISION} {{name: $n}}) SET d.target = $t, d.definition = $d",
                  n=name, t=target, d=definition)

    def pending_kinds(self) -> list[dict]:
        return self._run(
            f"MATCH (e:{Node.ENTITY}) WHERE e.proposed_kind IS NOT NULL "
            "RETURN e.proposed_kind AS name, count(e) AS entities, collect(e.name)[..5] AS examples, "
            "collect(DISTINCT e.created_by_source) AS sources ORDER BY entities DESC, name")

    def apply_kind(self, name: str, target: str) -> int:
        rows = self._run(f"MATCH (e:{Node.ENTITY} {{proposed_kind: $n}}) SET e.kind = $t, e.proposed_kind = null "
                         "RETURN count(e) AS c", n=name, t=target)
        return rows[0]["c"]

    def source_ids_replacing(self, target_id: str) -> list[str]:
        rows = self._run(f"MATCH (s:{Node.SOURCE} {{replaces: $id}}) RETURN s.id AS id ORDER BY id", id=target_id)
        return [r["id"] for r in rows]

    def relate(self, from_label: Node, from_id: str, rel: Rel, to_label: Node, to_id: str, **props: Any) -> None:
        if rel not in RELATIONSHIPS.get((from_label, to_label), set()):
            raise GraphError(f"{from_label} -[{rel}]-> {to_label} is not in the data model")
        rows = self._run(
            f"MATCH (a:{from_label} {{id: $a}}), (b:{to_label} {{id: $b}}) "
            f"MERGE (a)-[r:{rel}]->(b) SET r += $props RETURN count(r) AS n",
            a=from_id, b=to_id, props=props,
        )
        if not rows or rows[0]["n"] == 0:
            raise GraphError(f"cannot relate {from_id} to {to_id}: a node is missing")

    def add_statement(self, fact_id: str, source_id: str, passage: str, **props: Any) -> None:
        """Links a fact to a source that states it. Each distinct passage is kept in `passages`: a source may
        state a fact more than once (the rule, then a worked example), and a later one must not hide the first.
        `passage` stays the first one."""
        rows = self._run(
            f"MATCH (f:{Node.FACT} {{id: $f}}), (s:{Node.SOURCE} {{id: $s}}) "
            f"MERGE (f)-[r:{Rel.STATED_IN}]->(s) "
            "WITH r, coalesce(r.passages, CASE WHEN r.passage IS NULL THEN [] ELSE [r.passage] END) AS kept "
            "SET r += $props, r.passage = coalesce(r.passage, $p), "
            "r.passages = CASE WHEN $p IN kept THEN kept ELSE kept + $p END RETURN count(r) AS n",
            f=fact_id, s=source_id, p=passage, props=props,
        )
        if not rows or rows[0]["n"] == 0:
            raise GraphError(f"cannot relate {fact_id} to {source_id}: a node is missing")

    def traverse(self, label: Node, node_id: str, rel: Rel, direction: str = "out") -> list[dict]:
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

    def read(self, label: Node, node_id: str) -> dict | None:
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
