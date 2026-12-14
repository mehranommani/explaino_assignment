# Kranich knowledge graph

A small service that turns company documents and interview transcripts into a knowledge graph and answers
questions from it, for a given reader and date. `POST /ingest` adds one source, `POST /query` answers a question.
The graph lives in Neo4j; a language model reads text and phrases answers, and plain code decides what is
valid, what changed, who may decide and who may see what.

## How it works

The model understands text; code decides. The model reads a source, resolves names and phrases an answer. Code
decides what is valid, what replaced what, who may decide and who may see what, so a decision never depends on
how the model happens to word something, and a reader never sees more than the permission filter allows.

```mermaid
flowchart LR
    S[source] --> P[parse and split]
    P --> E[extract claims]
    E --> G[relevance gate]
    G --> R[resolve entities]
    R --> L[find the old value a change replaces]
    L --> D[decide per claim]
    D --> N[(Neo4j)]
    D --> O[ingest report]
```

A claim is one value about one thing, with where it applies, whether it is a rule or a practice, from when, and
who said it. Each claim ends in one of seven outcomes in the report: `added`, `confirmed`, `superseded`,
`disputed` (said by someone without the authority), `pending` (a proposal that is not approved yet), `ended`, and
`affected` (items that depend on something that changed).

```mermaid
flowchart LR
    Q[question, reader, date] --> U[understand]
    U --> F[find entities and facts]
    F --> V[permission filter]
    V --> T[pick by date and place]
    T --> A[phrase the answer]
    A --> C[check against the facts]
    C --> X[answer, sources, open points]
```

What the code enforces, in every read path (`/query`, the export):

- **Status** of a fact: `valid`, `superseded`, `disputed`, `proposed` or `ended`, with a validity window.
- **Rule or practice.** How things run in practice is never returned as the rule.
- **Scope.** Company-wide, or one location. An approved exception at one location does not change the rule elsewhere.
- **Authority.** Who may change which kind of fact is read from the approved governance documents, not hard-coded.
- **Visibility.** `visible_to` is applied to facts and to each source passage. The model never decides it.
- **Dates** keep their precision (a month stays a month, a day a day), and a question about a day before a fact
  existed gets "not known", not the later value.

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

## Load a folder of sources and ask the test questions

`scripts/load_sources.py` sends every source in a folder (PDF, Markdown, JSON) through `POST /ingest`, oldest
first, prints what each one did and keeps the full report in `results/ingest/<source id>.json`. Files without a
source metadata block are skipped. Sending the same source again changes nothing, so the script can be re-run.

```bash
uv run python scripts/load_sources.py <folder> --url http://localhost:8000
uv run python scripts/run_test_questions.py --url http://localhost:8000   # writes results/test_questions.md
```

`scripts/test_questions.json` holds the test questions: the question, who asks (role and location), the date, what
a person should find in the answer, and the checks that decide pass or fail. `results/test_questions.md` lists for
each question the answer, the facts and passages it rests on, the open points, the expectation and the result.
`tests/fixtures/unseen/` holds invented sources dated after the real ones (a new role and location, an e-mail, a
new document version, a governance change, an approval, a removal, an image) that the end-to-end tests load to
show that nothing in the code knows the company.

## Looking at the graph

**Neo4j Browser.** Open <http://localhost:7474>, connect to `bolt://localhost:7687` with the Neo4j user and
password from `.env`. The graph has three kinds of node (`Entity`, `Fact`, `Source`); a fact is `ABOUT` an entity,
`STATED_IN` one or more sources, and may be linked to other facts (`REPLACES`, `CONFLICTS_WITH`, `EXCEPTION_TO`,
`DEPENDS_ON`). A source's facts are written in one step when its ingest finishes, so the graph is empty until
the first source is done. Some queries to start with:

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

// what is not (yet) the rule: statements nobody with authority made, and proposals waiting for approval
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

## Use it from an agent (MCP)

`kg.mcp_server` is an MCP server (stdio) that lets an agent walk the graph as one reader. Raw Cypher would read
every node, including facts from restricted sources, so there is no such tool: every tool needs the reader's
`role` (and `location`) and answers through the same permission filter as the API.

| Tool | What it gives |
|---|---|
| `find_entities(name, role, location)` | entities whose name or alias contains `name`, exact matches first |
| `get_entity(entity_id, role, location)` | one entity |
| `get_facts(entity_id, role, location, as_of, status, kind)` | the facts about an entity this reader may see, with status, validity and sources |
| `traverse(from_id, relationship, role, location, direction)` | neighbours over one relationship type (`DEPENDS_ON` with `in` = what depends on it) |
| `get_history(fact_id, role, location)` | what a fact replaced and what replaced it, and the facts it conflicts with |
| `ask(question, role, location, as_of)` | the worded answer of `POST /query`, with facts, sources and open points |

Client configuration (Claude Desktop, Claude Code or any MCP client); the server reads `.env` in the project folder:

```json
{
  "mcpServers": {
    "kranich-graph": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/knowledge_graph", "python", "-m", "kg.mcp_server"]
    }
  }
}
```

## Tests

```bash
uv run pytest                  # 225 unit tests, no services needed
uv run pytest -m integration   # 100 tests against Neo4j (docker compose up -d neo4j) with a scripted model
uv run pytest -m e2e           # real model, real sources and the unseen ones
```

The end-to-end tests load the real sources through the API and check the graph, the answers and the
permissions against what the sources say. They need the Azure values in `.env` and an **empty** Neo4j, and they
empty it again when they finish, so point them at a scratch database (`NEO4J_URI`, `NEO4J_USER`,
`NEO4J_PASSWORD`), not the one you are working in. Model responses are cached in `.cache/llm`, so a second run is
fast and free.

## Limits and what comes next

- A role named as both proposer and changer in one source keeps only the right to propose (least privilege). A
  test asserts this, so it is a decision, not an accident.
- Entity names of restricted sources are visible in the export to every known reader; their statements and
  passages are not.
- Loading the same folder into an empty graph twice gives the same statements, but about 7% of facts land on a
  differently named entity, so ids differ between loads. The 33 questions pass on every load, but a decision that
  depends on where a claim lands can differ: the removal end-to-end test failed in one of three runs. Loading the
  same source twice into one graph changes nothing.
- Tables inside PDFs are only partly extracted.
- Ingest costs about 1.20 USD per interview; a lighter extraction prompt (see below) is the largest saving left.
  A question costs about 0.01 USD.
- The MCP server only reads: an agent cannot ingest through it. Its `ask` tool needs the model, like `POST /query`.

## Alternatives considered

Before settling on our own pipeline I ran two ready-made tools on the same sources with the same Azure OpenAI GPT-4o
deployment and the same retry allowance: [llm-graph-builder](https://github.com/neo4j-labs/llm-graph-builder) (its
backend in Docker, the way its UI drives it, 100-token chunks) and [langextract](https://github.com/google/langextract)
(a library for grounded extraction). Costs use list prices of 2.50 / 10.00 USD per million input / output tokens; the
real Azure price may differ, the ratios hold. Seconds include rate-limit waits, which differed between runs.

**Extraction on two interviews** (10 and 12 key items to find; "grounded" = the extracted text is in the source):

| | key items found | records | grounded | seconds | tokens | USD | scope, kind and date per record |
|---|---|---|---|---|---|---|---|
| this service, interview 2 | 10 / 10 | 233 | 233 | 293 | 251k | 1.17 | yes |
| this service, interview 3 | 12 / 12 | 203 | 203 | 217 | 174k | 0.89 | yes |
| langextract, interview 2 | 10 / 10 | 181 | 181 | 50 | 35k | 0.17 | only because our schema was given to it |
| langextract, interview 3 | 11 / 12 | 184 | 184 | 45 | 34k | 0.16 | same |
| llm-graph-builder core, interview 2 | 10 / 10 | 526 | 481 | 150 | 137k | 0.59 | no |
| llm-graph-builder core, interview 3 | 11 / 12 | 499 | 492 | 182 | 127k | 0.55 | no |

**The whole path.** Our ingest of one interview, with entity resolution, the judges and the write: 68 model calls,
255k tokens, about 1.20 USD; a question costs 3 to 5 calls, 3 to 4k tokens (about 0.01 USD) and 3 to 6 seconds.
llm-graph-builder loaded all six sources in 25 minutes and 1.08M tokens (about 4.7 USD) into 1,092 entity nodes and
579 chunks; its chat answers a question in 3 s with 1.4k tokens (vector mode) or 20 s with 10k tokens (graph mode).
Of the 33 test questions, the answer text passed the checks that can be applied to plain text in 18 (vector) and 17
(graph) cases; this service passes all 33, including the checks on the facts, sources and open points behind each
answer.

**What the tools do not have.** Neither keeps a status or validity per statement: asked for a day before the first
document existed, llm-graph-builder still answered 17:30, where this service says it is not known. Neither knows who
may change a rule, so nothing is superseded, disputed or left pending. llm-graph-builder has no per-source audience:
for a Truck Driver it listed the restricted interview as a source in 1 question (vector mode) and in 2 questions
(graph mode), and in one of them answered with its content. Its entities carry an id, an embedding and a description
only, its relationships a description, and its retrieval is a fixed Cypher template, so `visible_to`, validity and
authority would have to be added inside their backend. langextract has no storage, graph, merge or permissions at all.

So: langextract is the cheapest and fastest extractor and a good model for a lighter extraction prompt (it is the
largest cost lever left here); llm-graph-builder is a good generic chunk-search graph; neither replaces the parts
this service exists for.
