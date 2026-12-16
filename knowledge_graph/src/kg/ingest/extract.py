"""Run the extraction prompt over the chunks of a source and pass the result through the gate."""

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from kg.graph.models import Source
from kg.ingest.chunk import Chunk, halves
from kg.ingest.coverage import Coverage, check
from kg.ingest.gate import Gate
from kg.ingest.prompts import build_messages
from kg.ingest.schemas import ChunkExtraction, ExtractionResult, KnownEntity
from kg.llm.base import ImageInput, LLMProvider, LLMTruncated
from kg.llm.structured import complete_model

MIN_CHUNK_CHARS = 3


def extract_chunk(llm: LLMProvider, source: Source, chunk: Chunk, known: list[KnownEntity] | None = None,
                  images: list[ImageInput] | None = None, kinds: dict[str, str] | None = None) -> ChunkExtraction:
    messages = build_messages(source, chunk, known, has_image=bool(images), kinds=kinds)
    try:
        return complete_model(llm, "extract", messages, ChunkExtraction, images)
    except LLMTruncated:  # a dense table or matrix: more claims than one answer can hold
        parts = [] if images else halves(chunk)
        if not parts:
            raise
        done = [extract_chunk(llm, source, part, known, None, kinds) for part in parts]
        return _joined(done)


def _joined(parts: list[ChunkExtraction]) -> ChunkExtraction:
    return ChunkExtraction(claims=[c for d in parts for c in d.claims], entities=[e for d in parts for e in d.entities],
                           relations=[r for d in parts for r in d.relations],
                           left_out=[x for d in parts for x in d.left_out])


def _passages(extraction: ChunkExtraction) -> list[str]:
    return ([c.passage for c in extraction.claims] + [r.passage for r in extraction.relations]
            + [x.passage for x in extraction.left_out])


def extract_covered(llm: LLMProvider, source: Source, chunk: Chunk, known: list[KnownEntity] | None = None,
                    images: list[ImageInput] | None = None,
                    kinds: dict[str, str] | None = None) -> tuple[ChunkExtraction, Coverage]:
    """The chunk's extraction, and which of its sentences no claim, relation or left-out entry cites. Those are
    asked again once, on their own; what is still missing is reported, not guessed."""
    extraction = extract_chunk(llm, source, chunk, known, images, kinds)
    if images:  # an image has no sentences to account for
        return extraction, Coverage()
    coverage = check(chunk.text, _passages(extraction))
    if coverage.missing:
        again = replace(chunk, text="\n".join(coverage.missing))
        extraction = _joined([extraction, extract_chunk(llm, source, again, known, None, kinds)])
        coverage = check(chunk.text, _passages(extraction))
    return extraction, coverage


def extract_source(llm: LLMProvider, source: Source, chunks: list[Chunk], known: list[KnownEntity] | None = None,
                   images: list[ImageInput] | None = None, known_kinds: Iterable[str] = (),
                   max_workers: int = 4, kinds: dict[str, str] | None = None) -> ExtractionResult:
    todo = [c for c in chunks if images or len(c.text.strip()) >= MIN_CHUNK_CHARS]
    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        extractions = list(pool.map(lambda c: extract_covered(llm, source, c, known, images, kinds), todo))
    gate = Gate(source, frozenset([*known_kinds, *(kinds or {})]), has_images=bool(images))
    result = ExtractionResult()
    for chunk, (extraction, coverage) in zip(todo, extractions):
        result.coverage.add(coverage)
        claims, entities, relations, dropped = gate.apply(extraction, chunk.index, chunk.context)
        result.claims += claims
        result.entities += entities
        result.relations += relations
        result.dropped += dropped
    return result
