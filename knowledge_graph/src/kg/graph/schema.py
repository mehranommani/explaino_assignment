"""Constraints and indexes (data-model.md). Idempotent: safe to run at every start."""

from neo4j import Driver

from kg.graph.vocabulary import Node
from kg.llm.embeddings import DIMENSIONS

STATEMENTS = [
    f"CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:{Node.ENTITY}) REQUIRE n.id IS UNIQUE",
    f"CREATE CONSTRAINT fact_id IF NOT EXISTS FOR (n:{Node.FACT}) REQUIRE n.id IS UNIQUE",
    f"CREATE CONSTRAINT source_id IF NOT EXISTS FOR (n:{Node.SOURCE}) REQUIRE n.id IS UNIQUE",
    f"CREATE CONSTRAINT kind_decision_name IF NOT EXISTS FOR (n:{Node.KIND_DECISION}) REQUIRE n.name IS UNIQUE",
    f"CREATE INDEX fact_attribute IF NOT EXISTS FOR (n:{Node.FACT}) ON (n.attribute)",
    f"CREATE INDEX fact_subject IF NOT EXISTS FOR (n:{Node.FACT}) ON (n.subject_id)",
    f"CREATE INDEX fact_approval_ref IF NOT EXISTS FOR (n:{Node.FACT}) ON (n.approval_ref)",
    f"CREATE INDEX fact_status IF NOT EXISTS FOR (n:{Node.FACT}) ON (n.status)",
    f"CREATE INDEX fact_kind IF NOT EXISTS FOR (n:{Node.FACT}) ON (n.kind)",
    f"CREATE INDEX entity_kind IF NOT EXISTS FOR (n:{Node.ENTITY}) ON (n.kind)",
    f"CREATE INDEX entity_name IF NOT EXISTS FOR (n:{Node.ENTITY}) ON (n.name)",
    f"CREATE INDEX source_content_hash IF NOT EXISTS FOR (n:{Node.SOURCE}) ON (n.content_hash)",
    f"CREATE FULLTEXT INDEX entity_names IF NOT EXISTS FOR (n:{Node.ENTITY}) ON EACH [n.name, n.aliases]",
    f"CREATE VECTOR INDEX entity_embedding IF NOT EXISTS FOR (n:{Node.ENTITY}) ON (n.embedding) "
    f"OPTIONS {{indexConfig: {{`vector.dimensions`: {DIMENSIONS}, `vector.similarity_function`: 'cosine'}}}}",
    f"CREATE VECTOR INDEX fact_embedding IF NOT EXISTS FOR (n:{Node.FACT}) ON (n.embedding) "
    f"OPTIONS {{indexConfig: {{`vector.dimensions`: {DIMENSIONS}, `vector.similarity_function`: 'cosine'}}}}",
]


def ensure_schema(driver: Driver) -> None:
    with driver.session() as session:
        for statement in STATEMENTS:
            session.run(statement).consume()
