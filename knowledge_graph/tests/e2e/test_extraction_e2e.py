"""Real-LLM extraction on invented snippets (costs a few cents). Run: pytest -m e2e tests/e2e/test_extraction_e2e.py"""

import io
from datetime import date

import pytest
from PIL import Image, ImageDraw, ImageFont

from kg.config import get_settings
from kg.graph.models import Source
from kg.ingest.chunk import chunk_source
from kg.ingest.extract import extract_source
from kg.ingest.schemas import KnownEntity
from kg.llm.azure_openai import AzureOpenAIProvider
from kg.llm.base import ImageInput

pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def llm():
    return AzureOpenAIProvider(get_settings())


def interview(answer: str, question: str, when=date(2026, 5, 6)) -> Source:
    content = f"Erika Beispiel: {question}\n\nMax Muster: {answer}\n"
    return Source(id="INT-E2E", kind="interview_transcript", date=when, author="Max Muster",
                  role="Warehouse Manager", location="Hamburg", content=content,
                  extra={"interviewer": "Erika Beispiel (Process Manager)"})


def run(llm, source, known=None, **kw):
    # A second turn makes the transcript a real two-speaker interview for the chunker.
    return extract_source(llm, source, chunk_source(source), known, **kw)


def test_anecdote_and_small_talk_are_dropped_the_rule_is_kept(llm):  # T-GATE-03, T-GATE-04
    src = interview(
        "Late port orders always go into the plan for the day after next, that is the rule here in Hamburg. "
        "Last winter Karl's truck broke down near Passau and we lost two hours, what a day. "
        "And honestly, the bakery on the corner is much better than the one at the station.",
        "What happens with orders that come in late?")
    out = run(llm, src)
    kept = " ".join(c.statement + c.value for c in out.claims).lower()
    assert any("day after next" in (c.value + c.statement).lower() for c in out.claims), out.claims
    assert "karl" not in kept and "passau" not in kept and "bakery" not in kept
    types = {d.type for d in out.dropped}
    assert "anecdote" in types and "small_talk" in types, out.dropped


def test_example_and_counterfactual_are_dropped_no_example_entity(llm):  # T-GATE-01, T-GATE-02
    section = ("Orders entered after 15:00 are planned for the day after next.\n\n"
               "Example: Bluebell Gardening GmbH enters an order at 15:30. It is planned for the day after next.\n\n"
               "Had the quote been above 5,000 EUR, the Head of Logistics would have had to approve it.")
    src = Source(id="DOC-E2E", kind="process_document", date=date(2026, 2, 2), author="Ann Author",
                 role="Process Manager", location="company-wide", content="# 2 Order cut-off\n\n" + section)
    out = run(llm, src)
    types = {d.type for d in out.dropped}
    assert {"example", "counterfactual"} <= types, out.dropped
    assert any("15:00" in c.value or "15:00" in c.statement for c in out.claims), out.claims
    assert all("bluebell" not in c.subject_name.lower() for c in out.claims)
    assert all("bluebell" not in e.name.lower() for e in out.entities)


def test_relative_date_is_resolved_against_the_source_date(llm):  # T-GATE-05 (date part), T-TIME
    src = interview("Since Monday the list comes at five, 17:00. Until last week it was 17:30.",
                    "When does the loading list reach you?")
    known = [KnownEntity("Loading list", "document", ("Ladeliste",))]
    out = run(llm, src, known)
    new = [c for c in out.claims if "17:00" in c.value]
    assert new, out.claims
    assert new[0].proposed_valid_from == "2026-05-04" and new[0].precision == "day"
    assert new[0].date_phrase and "monday" in new[0].date_phrase.lower()


def test_speaker_is_resolved_from_context_and_scope_is_the_speakers_site(llm):
    src = interview("We hand the loading list to the night shift lead, he signs it off.",
                    "Who takes the loading list in your warehouse?")
    out = run(llm, src)
    assert out.claims, out.dropped
    assert all(c.where.lower() in ("hamburg", "company-wide") for c in out.claims)
    assert all(c.speaker_person == "Max Muster" for c in out.claims)


def _sketch() -> bytes:
    img = Image.new("RGB", (900, 360), "white")
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=30)
    for i, text in enumerate(["Process: Order handling (sketch)", "1. Order intake - until 15:00",
                              "2. Tour plan freeze - 17:00", "3. Loading list to warehouse - at the freeze"]):
        d.text((30, 30 + i * 80), text, fill="black", font=font)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def test_image_source_gives_claims_with_capped_confidence(llm):  # T-GATE-10
    src = Source(id="IMG-E2E", kind="image", date=date(2026, 6, 1), author="Ann Author", role="Process Manager",
                 location="Munich")
    out = run(llm, src, images=[ImageInput(_sketch())])
    assert out.claims, out.dropped
    assert max(c.confidence for c in out.claims) <= 0.6
    assert any("17:00" in c.value for c in out.claims), [(c.subject_name, c.attribute, c.value) for c in out.claims]
