"""Constraints and indexes (data-model.md). Idempotent: safe to run at every start."""

from neo4j import Driver

from kg.llm.embeddings import DIMENSIONS

STATEMENTS = [
    "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (n:Entity) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT fact_id IF NOT EXISTS FOR (n:Fact) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT source_id IF NOT EXISTS FOR (n:Source) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT kind_decision_name IF NOT EXISTS FOR (n:KindDecision) REQUIRE n.name IS UNIQUE",
    "CREATE INDEX fact_attribute IF NOT EXISTS FOR (n:Fact) ON (n.attribute)",
    "CREATE INDEX fact_status IF NOT EXISTS FOR (n:Fact) ON (n.status)",
    "CREATE INDEX fact_kind IF NOT EXISTS FOR (n:Fact) ON (n.kind)",
    "CREATE INDEX entity_kind IF NOT EXISTS FOR (n:Entity) ON (n.kind)",
    "CREATE INDEX entity_name IF NOT EXISTS FOR (n:Entity) ON (n.name)",
    "CREATE INDEX source_content_hash IF NOT EXISTS FOR (n:Source) ON (n.content_hash)",
    "CREATE FULLTEXT INDEX entity_names IF NOT EXISTS FOR (n:Entity) ON EACH [n.name, n.aliases]",
    "CREATE VECTOR INDEX entity_embedding IF NOT EXISTS FOR (n:Entity) ON (n.embedding) "
    f"OPTIONS {{indexConfig: {{`vector.dimensions`: {DIMENSIONS}, `vector.similarity_function`: 'cosine'}}}}",
]


def ensure_schema(driver: Driver) -> None:
    with driver.session() as session:
        for statement in STATEMENTS:
            session.run(statement).consume()
