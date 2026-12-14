"""HTTP API: ingest, query and the read-only views of the graph."""

import datetime as dt
from collections.abc import Callable, Sequence
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from neo4j import Driver, GraphDatabase

from kg.config import get_settings
from kg.export.schemas import DroppedList, FactListing, GraphExport
from kg.export.service import Exporter, NotAllowed, NotFound
from kg.graph.repository import GraphRepository
from kg.graph.schema import ensure_schema
from kg.graph.vocabulary import FactStatus
from kg.ingest.parse import (
    ParsedSource,
    ParseError,
    from_json,
    from_markdown,
    from_pdf,
    parse_file,
)
from kg.ingest.pipeline import Ingestor
from kg.ingest.report import IngestReport
from kg.llm.base import LLMError
from kg.llm.factory import build_provider
from kg.query.schemas import QueryRequest, QueryResponse
from kg.query.service import Querier


def default_ingestor(driver: Driver) -> Ingestor:
    return Ingestor(GraphRepository(driver), build_provider(get_settings()))


def querier_of(ingestor: Ingestor) -> Querier:
    """Questions and sources share one graph, one model and one clock."""
    return Querier(ingestor.repo, ingestor.llm, ingestor.today, ingestor.embed_fn)


async def read_source(request: Request) -> ParsedSource:
    """JSON in the assignment's format, a multipart upload (`file` + metadata fields), or a raw
    Markdown / PDF body whose metadata comes from the query string."""
    kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
    try:
        if kind == "application/json":
            body = await request.json()
            if not isinstance(body, dict):
                raise ParseError("the JSON body must be an object with the source's fields")
            return from_json(body)
        if kind == "multipart/form-data":
            form = await request.form()
            upload = form.get("file")
            if upload is None or isinstance(upload, str):
                raise ParseError("multipart upload needs a `file` part")
            meta = {k: v for k, v in form.items() if k != "file" and isinstance(v, str)}
            return parse_file(upload.filename or "", await upload.read(), meta)
        meta = dict(request.query_params)
        if kind in ("text/markdown", "text/plain"):
            return from_markdown((await request.body()).decode("utf-8-sig"), meta)
        if kind == "application/pdf":
            return from_pdf(await request.body(), meta)
    except ParseError as err:
        raise HTTPException(422, str(err)) from None
    raise HTTPException(415, "send JSON, multipart/form-data, text/markdown or application/pdf")


def create_app(make_ingestor: Callable[[Driver], Ingestor] = default_ingestor,
               admin_roles: Sequence[str] | None = None) -> FastAPI:
    """`admin_roles` (default: the ADMIN_ROLES setting) may read what the relevance gate dropped."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        s = get_settings()
        app.state.driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
        ensure_schema(app.state.driver)
        app.state.ingestor = make_ingestor(app.state.driver)
        app.state.querier = querier_of(app.state.ingestor)
        roles = admin_roles if admin_roles is not None else [r.strip() for r in s.admin_roles.split(",") if r.strip()]
        app.state.exporter = Exporter(app.state.ingestor.repo, list(roles))
        yield
        app.state.driver.close()

    app = FastAPI(title="Kranich knowledge graph", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict[str, str]:
        try:
            app.state.driver.verify_connectivity()
        except Exception:
            return {"status": "degraded", "neo4j": "unreachable"}
        return {"status": "ok", "neo4j": "ok"}

    @app.post("/ingest", response_model=IngestReport)
    async def ingest(request: Request) -> IngestReport:
        parsed = await read_source(request)
        try:
            return await run_in_threadpool(app.state.ingestor.ingest, parsed)
        except LLMError as err:
            raise HTTPException(502, f"the language model could not process the source: {err}") from None

    @app.post("/query", response_model=QueryResponse)
    async def query(body: QueryRequest) -> QueryResponse:
        try:
            return await run_in_threadpool(app.state.querier.ask, body)
        except LLMError as err:
            raise HTTPException(502, f"the language model could not process the question: {err}") from None

    def reader_view(call: Callable, *args, **kwargs):
        try:
            return call(*args, **kwargs)
        except NotAllowed as err:
            raise HTTPException(403, str(err)) from None
        except NotFound as err:
            raise HTTPException(404, str(err)) from None

    # `location` is part of who is asking; it never changes what a reader may see.
    @app.get("/graph/export", response_model=GraphExport)
    def graph_export(role: str = Query(min_length=1), location: str | None = None,
                     include_content: bool = False) -> GraphExport:
        return reader_view(app.state.exporter.export, role, location, include_content)

    @app.get("/graph/facts", response_model=FactListing)
    def graph_facts(role: str = Query(min_length=1), location: str | None = None, entity: str | None = None,
                    status: FactStatus | None = None, kind: Literal["rule", "practice"] | None = None,
                    as_of: dt.date | None = None) -> FactListing:
        return reader_view(app.state.exporter.facts, role, location, entity, status, kind, as_of)

    @app.get("/graph/sources/{source_id}/dropped", response_model=DroppedList)
    def graph_dropped(source_id: str, role: str = Query(min_length=1), location: str | None = None) -> DroppedList:
        return reader_view(app.state.exporter.dropped, role, location, source_id)

    return app


app = create_app()
