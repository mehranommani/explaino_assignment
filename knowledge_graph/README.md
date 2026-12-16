# Kranich knowledge graph

A small service that reads company documents and interview transcripts, builds a knowledge graph from them and
answers questions from it. You ask as a certain person (a role at a location) on a certain date, and you only get
what that person is allowed to see.

There are two endpoints. `POST /ingest` adds one source and `POST /query` answers one question. The graph lives in
Neo4j. GPT-4o on Azure reads the text and writes the answers, but it never decides anything. Plain code does that:
what is valid, what replaces an older value, who may change a rule and who may see a fact.

## How it works

When you add a source, it is cut into parts and the model pulls out claims, for example "the tour plan is frozen at
17:00". A claim also says where it applies, whether it is a rule or just how people work, from when, and who said
it. Small talk is dropped. Names are matched to entities (a process, a step, a role, a place), so "the freeze" and
"tour plan freeze" become one thing. If a claim changes a value, the service looks for the old value, even when it
was filed under another name. Then the code decides what happens to each claim and saves the whole source in one
transaction. You get a report back with seven outcomes:

| outcome | meaning |
|---|---|
| `added` | new knowledge |
| `confirmed` | said again, nothing changes |
| `superseded` | replaces an older value, which stays as history |
| `disputed` | said by someone who may not decide this, so it is not the rule |
| `pending` | a proposal that still needs approval |
| `ended` | no longer true from a given day, kept as history |
| `affected` | something depends on what changed, for example a step that used the old time |

The report starts with a short summary of what changed, names each changed value (old, new and from when), says who
can read the source, and lists what was dropped and why.

Sending the same file again changes nothing. The same source id with new content is a new version: a value it
changes replaces the old one, which stays as history.

When you ask a question, the model first reads it and says what it is about. The code then finds the matching facts,
removes everything this reader may not see, and keeps the facts that are valid on that date and at that place. The
model writes the answer from those facts only, and the code checks the answer against them. Next to the answer you
get the facts and passages behind it, and the open points: things that are not the rule, such as a disputed claim, a
proposal, or how work happens to run.

```mermaid
flowchart LR
    S[source] --> I[ingest] --> G[(graph)]
    G --> Q[query] --> A[answer]
    R[reader and date] --> Q
```

A few rules the code always keeps:

- How work really runs is never given as the rule.
- A location exception only counts at its location.
- Who may change which rule is read from the approved governance documents. No role is hard-coded.
- `visible_to` is checked on every fact and passage, on every way of reading the graph. The model never decides it.
- A name in `visible_to` is matched to a role or group by its name or alias, never by meaning. A name that matches
  nothing gives nobody access, and the report says so. It does not matter which source is uploaded first.
- Which group a role belongs to is read from source metadata, approved documents and decision notes, not from
  interviews or e-mails.
- If you ask about a day before something existed, the answer is "not known", not the later value.

## Run it

You need Docker and an Azure OpenAI deployment.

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

A source can also be sent as `multipart/form-data` (a `file` plus the metadata as fields), or as a raw Markdown or
PDF body with the metadata in the query string.

## Loading a folder and the test questions

`scripts/load_sources.py` sends every source in a folder (PDF, Markdown or JSON) to `/ingest`, oldest first. It
prints what each source did. With `--out <folder>` it also saves the full report of each source there. A report quotes
the source text, so keep that folder out of git. Files without a source metadata block are skipped. Sending the same
source twice changes nothing, so you can run it again.

```bash
uv run python scripts/load_sources.py <folder> --url http://localhost:8000
uv run python scripts/run_test_questions.py --url http://localhost:8000   # writes results/test_questions.md
```

`scripts/test_questions.json` has the 33 test questions. Each one has the question, who asks, the date, what the
answer should contain and the checks that decide pass or fail. `results/test_questions.md` shows the answer, the
facts and passages behind it, the open points and the result for each question. All 33 pass.

`tests/fixtures/unseen/` has invented sources that are newer than the real ones: a new role and location, an
e-mail, a new document version, a governance change, an approval, a removal and an image. The end-to-end tests load
them to check that nothing in the code knows this company.

## Looking at the graph

The graph has three kinds of node: `Entity` (a thing the company talks about), `Fact` (one statement about an
entity) and `Source` (a document or an interview). A fact points to its entity with `ABOUT` and to where it was said
with `STATED_IN`. Facts can also point to other facts: `REPLACES`, `CONFLICTS_WITH`, `EXCEPTION_TO` and
`DEPENDS_ON`. A source is written in one step when its ingest ends, so the graph stays empty until the first source
is done.

![The graph after loading the six sources, drawn in the Neo4j Browser. Each dot is a node, each line a relationship.](images/graph.png)

To look at it in the Neo4j Browser, open <http://localhost:7474> and connect to `bolt://localhost:7687` with the
user and password from `.env`. Some queries to start with:

```cypher
// what is in there
MATCH (n) RETURN labels(n)[0] AS type, count(*) AS nodes

// every fact about a thing, oldest first, with its status
MATCH (f:Fact)-[:ABOUT]->(e:Entity) WHERE toLower(e.name) CONTAINS 'freeze'
RETURN e.name, f.attribute, f.value, f.kind, f.status, f.valid_from, f.valid_to ORDER BY f.valid_from

// a fact, what it replaces or conflicts with, and where it was said
MATCH p = (f:Fact)-[:ABOUT|STATED_IN|REPLACES|CONFLICTS_WITH|EXCEPTION_TO|DEPENDS_ON]-(x) RETURN p LIMIT 60

// statements with the passage they come from
MATCH (f:Fact)-[r:STATED_IN]->(s:Source) RETURN f.statement, s.id, r.passage LIMIT 25

// what is not the rule (yet): claims by someone without authority, and proposals waiting for approval
MATCH (f:Fact) WHERE f.status IN ['disputed', 'proposed'] RETURN f.statement, f.status, f.approval_ref

// who may read each source
MATCH (s:Source)-[:VISIBLE_TO]->(a:Entity) RETURN s.id, collect(a.name) AS audience
```

The Browser shows everything in the database and ignores permissions. It is for whoever runs the service.

The same graph is available through the API, filtered for one reader with the same permission filter that
`/query` uses. The reader's location is part of who is asking, but it never changes what is shown.

- `GET /graph/export?role=Truck Driver&location=Berlin` returns the entities, facts (every status), sources and
  links this reader may see. Source text only comes with `&include_content=true`. A fact is shown if the reader may
  see at least one of its sources, and then only those sources are listed.
- `GET /graph/facts?role=...&entity=...&status=...&kind=...&as_of=...` returns a plain list of facts. `entity` can be
  a name, an alias or an id. `kind` is `rule` or `practice`. `as_of` keeps the facts that hold on that day.
- `GET /graph/sources/{id}/dropped?role=...` shows what the gate left out of a source, and why. Only the roles in
  `ADMIN_ROLES` (default `Head of Logistics, Process Office`) can read it, and only for sources they may see. Other
  roles get `403`, and a source they cannot see gives `404`.

An unknown role gets an empty result, not an error. Anything a hidden source said is left out: its facts, its text,
its id, any reason that names it and any entity description written from it. Entity names and the structure between
entities (which step belongs to which process) are shown to every known reader.

## Using it from an agent (MCP)

`kg.mcp_server` is an MCP server (over stdio), so an agent can walk the graph as one reader. There is no raw Cypher
tool on purpose, because it would read every node, including facts from restricted sources. Every tool needs the
reader's `role` (and `location`) and goes through the same permission filter as the API. The tools only read.

- `find_entities(name)`: entities whose name or alias contains `name`, exact matches first.
- `get_entity(entity_id)`: one entity.
- `get_facts(entity_id, as_of, status, kind)`: the facts about an entity that this reader may see.
- `traverse(from_id, relationship, direction)`: the neighbours over one kind of link. `DEPENDS_ON` with `in` means
  "what depends on this".
- `get_history(fact_id)`: what a fact replaced, what replaced it and what it conflicts with.
- `ask(question, as_of)`: the answer from `/query`, with facts, sources and open points. This one needs the model.

Client configuration for Claude Desktop, Claude Code or any other MCP client. The server reads `.env` from the
project folder:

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
uv run pytest -m integration   # 100 tests against Neo4j (docker compose up -d neo4j), with a scripted model
uv run pytest -m e2e           # the real model, with the real sources and the unseen ones
```

The end-to-end tests load the real sources through the API and check the graph, the answers and the permissions
against what the sources say. They need the Azure values in `.env` and an empty Neo4j, and they empty it again when
they finish, so point them at a scratch database (`NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`) and not the one you
work in. Model answers are cached in `.cache/llm`, so a second run is fast and free.

## Known problems

These are the weak spots I know about, with what I would do about them.

### Ids can change when you reload

If I load the same folder into an empty graph twice, the statements are the same, but about 7 in 100 facts end up
under a differently named entity. The id of a fact is built from its entity, attribute, place and value, so those
facts get new ids. The 33 questions pass every time. One end-to-end test (the removal of the Friday debrief) failed
once in three runs because of it.

I have not found why the name matching differs between two loads. My guess is the order in which things arrive. The
same weakness stores one statement under several entities: 29 of 1,718 facts are word-for-word copies, and many more
say the same in other words. The service has to find those copies later to replace old values correctly.

The first fix is to make the name matching choose in a fixed order. The bigger fix is to store each statement once
and link it to every entity it is about, so it matters much less where a claim lands. That needs a check for "same
meaning?", a full reload and a re-run of all tests, so I did not start it.

### A role cannot both propose and change a rule

If one source says a role may propose new exceptions and also change approved ones, only "propose" is kept. The
unseen governance update does this for the Dispatch Team Lead, so a later e-mail from that role changes nothing. I
did this on purpose: ignoring a valid change is better than letting someone change a rule they may not. A test
checks it. To fix it properly, the two rights need to be stored separately.

### Entity names of restricted sources are visible

The export shows every entity name to every known reader. If a name only appears in a restricted interview, a reader
can see the name, but not its statements, its text or its source id. I kept the names so that the structure is
complete for everyone. A stricter rule would hide an entity when every source that mentions it is hidden from the
reader.

### Figures in tables, and new versions

Tables are read as rows with their headings. A figure from a table, such as the number of vehicles at a site, can
still be labelled as practice instead of rule, and can be stored twice under two names.

A new version of a document replaces the values it changes, but a sentence that was removed from it is not ended
yet. Comparing the two versions fact by fact would do that.

### Cost

Ingesting one interview costs about 1.20 USD, and about 70% of that is the extraction step (174k of 255k tokens in
the interview I measured). A question costs about 0.01 USD. A shorter extraction prompt, or langextract for this
step only, could bring the ingest cost down a lot. I would only keep it if all tests still pass.

With another day I would do these in this order: ids, versions, roles, cost, names, tables.

## Alternatives I tried

Before building my own pipeline I tried two ready-made tools on the same sources, with the same GPT-4o deployment:
[llm-graph-builder](https://github.com/neo4j-labs/llm-graph-builder) (its backend in Docker, driven the way its web
page does it, with 100-token chunks) and [langextract](https://github.com/google/langextract) (a library that
extracts text together with its exact position in the source). Costs use list prices of 2.50 and 10.00 USD per
million input and output tokens. Real Azure prices may differ, but the ratios stay the same. Seconds include waiting
for rate limits, which differed between runs.

First, only the extraction, on two interviews with 10 and 12 key items to find. "Found in source" means the
extracted text really is in the source.

| | key items found | records | found in source | seconds | tokens | USD | scope, kind and date per record |
|---|---|---|---|---|---|---|---|
| this service, interview 2 | 10 / 10 | 233 | 233 | 293 | 251k | 1.17 | yes |
| this service, interview 3 | 12 / 12 | 203 | 203 | 217 | 174k | 0.89 | yes |
| langextract, interview 2 | 10 / 10 | 181 | 181 | 50 | 35k | 0.17 | only because I gave it our schema |
| langextract, interview 3 | 11 / 12 | 184 | 184 | 45 | 34k | 0.16 | same |
| llm-graph-builder core, interview 2 | 10 / 10 | 526 | 481 | 150 | 137k | 0.59 | no |
| llm-graph-builder core, interview 3 | 11 / 12 | 499 | 492 | 182 | 127k | 0.55 | no |

Then the whole path. One interview through this service (matching names, checking overlaps, saving) takes 68 model
calls and 255k tokens, about 1.20 USD. A question takes 3 to 5 calls, 3 to 4k tokens (about 0.01 USD) and 3 to 6
seconds. llm-graph-builder loaded all six sources in 25 minutes and 1.08M tokens (about 4.7 USD), into 1,092 entity
nodes and 579 chunks. Its chat answers in 3 s with 1.4k tokens (vector mode) or in 20 s with 10k tokens (graph mode).
On the 33 test questions its answer text passed the checks that work on plain text in 18 cases (vector) and 17
(graph). This service passes all 33, including the checks on the facts, sources and open points behind each answer.

What the two tools don't have matters more than the numbers. Neither keeps a status or dates for each statement.
Asked about a day before the first document existed, llm-graph-builder still answered 17:30, where this service says
it is not known. Neither knows who may change a rule, so nothing is replaced, disputed or left pending.
llm-graph-builder has no audience per source: for a Truck Driver it named the restricted interview as a source in 1
question (vector mode) and 2 questions (graph mode), and once it answered with its content. Its entities only hold
an id, an embedding and a description, so `visible_to`, dates and authority would have to be built into its backend.
langextract has no storage, graph, merging or permissions at all.

In short, langextract is the cheapest and fastest extractor and a good model for a lighter extraction prompt, which
is the biggest cost saving left here. llm-graph-builder is a good general graph for searching chunks. Neither
replaces what this service is for.
