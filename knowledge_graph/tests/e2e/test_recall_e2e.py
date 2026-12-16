"""Recall of extraction on hand-checked facts of the real sources: for each listed sentence, a claim that cites it
must survive the gate with the expected value. Run when the prompt, the model, the reader or the chunker changes:
pytest -m e2e tests/e2e/test_recall_e2e.py. The list lives in data/recall/ (not published); without it the test
is skipped."""

from pathlib import Path

import pytest
import yaml

from kg.config import get_settings
from kg.ingest.chunk import chunk_source
from kg.ingest.extract import extract_covered
from kg.ingest.gate import Gate, normalise_text, passage_in
from kg.ingest.parse import parse_file
from kg.llm.factory import build_provider

pytestmark = pytest.mark.e2e

DATA = Path(__file__).parents[3] / "data"
RECALL_SET = DATA / "recall" / "recall_set.yaml"
MIN_RECALL = 0.9  # raise it when extraction gets better; a drop below it fails


def _cites(passage: str, text: str) -> bool:
    """The claim's passage and the hand-checked sentence overlap: one contains the other's words in order."""
    return passage_in(passage, normalise_text(text)) or passage_in(text, normalise_text(passage))


def test_extraction_finds_the_hand_checked_facts():
    if not RECALL_SET.exists():
        pytest.skip("data/recall/recall_set.yaml is not here (it is not published)")
    items = yaml.safe_load(RECALL_SET.read_text(encoding="utf-8"))["items"]
    llm = build_provider(get_settings())
    found, missed = 0, []
    for file in dict.fromkeys(i["file"] for i in items):
        source = parse_file(file, (DATA / file).read_bytes()).source
        chunks = chunk_source(source)
        gate = Gate(source)
        for item in (i for i in items if i["file"] == file):
            text = normalise_text(item["text"])  # the exact sentence first: its words may recur elsewhere
            chunk = (next((c for c in chunks if text in normalise_text(c.text)), None)
                     or next((c for c in chunks if passage_in(item["text"], normalise_text(c.text))), None))
            assert chunk is not None, f"{file}: the reader lost the text {item['text']!r}"
            extraction, _ = extract_covered(llm, source, chunk)
            kept = gate.apply(extraction, chunk.index, chunk.context)[0]
            if any(_cites(c.passage, item["text"]) and all(v.casefold() in c.value.casefold() for v in item["value"])
                   for c in kept):
                found += 1
            else:
                missed.append(f"{file}: {item['text']}")
    recall = found / len(items)
    print(f"recall {found}/{len(items)}; missed: {missed}")
    assert recall >= MIN_RECALL, f"recall {recall:.2f} below {MIN_RECALL}; missed: {missed}"
