# Explaino assignment

Two small projects, each in its own folder with its own README.

## 1. LRU cache

[`lru_cache/`](lru_cache/README.md)

A cache with a fixed size that throws out the least recently used entry when it is full, with `get` and `put` both
in O(1). It uses a dict and a doubly linked list. The README explains how I got there, starting from the slow first
idea, and lists the edge cases the tests cover.

```bash
cd lru_cache
pip install pytest
pytest
```

## 2. Knowledge graph

[`knowledge_graph/`](knowledge_graph/README.md)

A service that reads company documents and interview transcripts about a made-up carrier (Kranich Fracht GmbH),
builds a knowledge graph from them and answers questions from it. You ask as a certain person (a role at a location)
on a certain date, and you only get what that person may see.

- `POST /ingest` adds one source.
- `POST /query` answers one question.
- The graph is in Neo4j. GPT-4o on Azure reads the text and writes the answers. The decisions are made by code, not
  by the model: what is valid, what replaces an older value, who may change a rule and who may see a fact.

To try it you need Docker and an Azure OpenAI deployment:

```bash
cd knowledge_graph
cp .env.example .env        # fill in the Azure OpenAI values and a Neo4j password
docker compose up --build   # the API is on http://localhost:8000
```

The real sources (the PDFs) are not in this repository. The loader script in the service README sends a folder of
them to the API, and a second script asks the 33 test questions. The questions and the answers I got are in
`knowledge_graph/scripts/test_questions.json` and `knowledge_graph/results/test_questions.md`. All 33 pass.

The service README also covers the MCP server for agents, the tests, the problems I know about, and the two
ready-made tools (llm-graph-builder and langextract) that I tried before building my own pipeline.
