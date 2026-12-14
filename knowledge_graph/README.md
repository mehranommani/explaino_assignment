# Kranich knowledge graph

A small service that turns company documents and interview transcripts into a knowledge graph and answers
questions from it, for a given reader and date. `POST /ingest` adds one source, `POST /query` answers a question.
The graph lives in Neo4j; a language model reads text and phrases answers, and plain code decides what is
valid, what changed, who may decide and who may see what.

## Run it

Prerequisites: Docker, and an Azure OpenAI deployment for the language model.

```bash
cp .env.example .env        # fill in the Azure OpenAI values and a Neo4j password
docker compose up --build   # Neo4j on :7474/:7687, the API on :8000
curl localhost:8000/health
```

Add a source, then ask a question:

```bash
curl -X POST localhost:8000/ingest -H 'content-type: application/json' -d '{
  "id": "DOC-01", "kind": "process_document", "title": "Standard Operating Procedures",
  "date": "2026-01-15", "author": "Friederike Albers", "role": "Process Manager",
  "location": "company-wide", "status": "approved", "approved_by": "Dr. Ingrid Hallvorsen (Head of Logistics)",
  "visible_to": ["all employees"], "content": "..." }'

curl -X POST localhost:8000/query -H 'content-type: application/json' -d '{
  "question": "When is the tour plan frozen?", "as_of": "2026-06-01",
  "reader": {"role": "Dispatch Team Lead", "location": "Munich"} }'
```

A source can also be sent as `multipart/form-data` (a `file` plus metadata fields), or as a raw Markdown or
PDF body with the metadata in the query string.

## Looking at the graph

**Neo4j Browser.** Open <http://localhost:7474>, connect to `bolt://localhost:7687` with the Neo4j user and
password from `.env`. The graph has three kinds of node (`Entity`, `Fact`, `Source`); a fact is `ABOUT` an entity,
`STATED_IN` one or more sources, and may be linked to other facts (`REPLACES`, `CONFLICTS_WITH`, `EXCEPTION_TO`,
`DEPENDS_ON`). Some queries to start with:

```cypher
// what is in there
MATCH (n) RETURN labels(n)[0] AS type, count(*) AS nodes

// every fact about a thing, oldest first, with its status
MATCH (f:Fact)-[:ABOUT]->(e:Entity) WHERE toLower(e.name) CONTAINS 'freeze'
RETURN e.name, f.attribute, f.value, f.kind, f.status, f.valid_from, f.valid_to ORDER BY f.valid_from

// a fact, what it replaces or conflicts with, and where it was said
MATCH p = (f:Fact)-[:ABOUT|STATED_IN|REPLACES|CONFLICTS_WITH|EXCEPTION_TO|DEPENDS_ON]-(x) RETURN p LIMIT 60

// statements with the passage that carries them
MATCH (f:Fact)-[r:STATED_IN]->(s:Source) RETURN f.statement, s.id, r.passage LIMIT 25

// what is not (yet) the rule
MATCH (f:Fact) WHERE f.status IN ['disputed', 'proposed'] RETURN f.statement, f.status, f.approval_ref

// who may read each source
MATCH (s:Source)-[:VISIBLE_TO]->(a:Entity) RETURN s.id, collect(a.name) AS audience
```

The Browser shows everything in the database. It is the view of the people who run the service; it does not
apply a reader's permissions.

**Reader-aware export.** The same graph through the API, filtered for one reader by the permission filter
that `POST /query` uses. The reader's location is part of who is asking and never changes what is shown.

| Request | Returns |
|---|---|
| `GET /graph/export?role=Truck Driver&location=Berlin` | entities, facts (every status), sources, relationships. Source text only with `&include_content=true`. A fact appears if the reader may see at least one of its sources, and then lists only those. |
| `GET /graph/facts?role=…&entity=…&status=…&kind=…&as_of=…` | a readable list of facts; `entity` is a name, alias or id, `status` is `valid`, `superseded`, `disputed`, `proposed` or `ended`, `kind` is `rule` or `practice`, `as_of` keeps the facts in force on that day |
| `GET /graph/sources/{id}/dropped?role=…` | what the relevance gate left out of a source, and why. Only for the roles or groups in `ADMIN_ROLES` (default `Head of Logistics, Process Office`) and only for sources they may see themselves: `403` for other roles, `404` for a source they cannot see. |

An unknown role gets an empty result, not an error. Whatever a hidden source said is left out: its facts, its
text, its id, free-text reasons that name it, and entity descriptions written from it. Entity names and the
structure between entities (which step is part of which process) are shown to every known reader.
