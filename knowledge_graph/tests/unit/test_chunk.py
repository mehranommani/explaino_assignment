from kg.graph.models import Source
from kg.ingest.chunk import CHUNK_MAX, chunk_source

INTERVIEW = """Erika Beispiel: [00:00] Thanks for your time. Where does the day start?

Max Muster: Fine. It starts with the order intake. Orders are due by 15:00.

[01:10] After that the plan is built and frozen.

Erika Beispiel: And what happens with late orders?

Note: this is not a speaker line, just wrapped text.

Max Muster: They wait for the next day.

Erika Beispiel: Who decides?

Max Muster: The dispatch lead.
"""


def interview(content=INTERVIEW):
    return Source(id="INT-X", kind="interview_transcript", author="Max Muster", content=content,
                  extra={"interviewer": "Erika Beispiel (Process Manager)"})


def test_one_chunk_per_answer_and_the_question_travels_with_it():
    chunks = chunk_source(interview())
    assert [c.speaker for c in chunks] == ["Max Muster"] * 3
    assert chunks[0].context.startswith("Erika Beispiel: [00:00] Thanks")
    assert "late orders" in chunks[1].context
    assert chunks[1].text == "They wait for the next day."
    assert chunks[2].context.endswith("Who decides?") and chunks[2].text == "The dispatch lead."
    assert chunks[0].timestamp == "01:10"


def test_offsets_point_at_the_exact_text():
    content = interview().content
    for c in chunk_source(interview()):
        assert content[c.start:c.end] == c.text


def test_a_note_line_is_not_a_turn():
    chunks = chunk_source(interview())
    assert len(chunks) == 3 and all(not c.text.startswith("Note:") for c in chunks)
    assert "Note: this is not a speaker line" in chunks[1].context  # stays in the question text


def test_long_answer_splits_only_between_paragraphs():
    para = "This is one full sentence about the process. " * 40
    content = f"Erika Beispiel: Tell me everything.\n\nMax Muster: {para}\n\n{para}\n\n{para}\n\n{para}\n"
    chunks = chunk_source(interview(content))
    assert len(chunks) >= 2
    assert all(c.text.endswith(".") for c in chunks) and all(c.context == "Erika Beispiel: Tell me everything." for c in chunks)
    assert all(len(c.text) <= CHUNK_MAX for c in chunks)


DOC = """Kranich Fracht GmbH - Version 3

1 Purpose and scope

1.1 Purpose

This document describes the planning.

1.2 Scope

Applies company-wide.

2 Tour planning

Steps:

1. Collect the orders.
2. Build the plan.

2.1 Freeze

The plan is frozen at 17:00.
"""


def test_document_sections_with_heading_path():
    s = Source(id="DOC-X", kind="process_document", content=DOC)
    chunks = chunk_source(s)
    paths = [(c.context, c.text.splitlines()[0]) for c in chunks]
    assert paths[0] == ("", "Kranich Fracht GmbH - Version 3")
    assert ("1 Purpose and scope > 1.1 Purpose", "This document describes the planning.") in paths
    assert ("1 Purpose and scope > 1.2 Scope", "Applies company-wide.") in paths
    assert ("2 Tour planning", "Steps:") in paths
    assert ("2 Tour planning > 2.1 Freeze", "The plan is frozen at 17:00.") in paths
    steps = next(c for c in chunks if c.text.startswith("Steps:"))
    assert "1. Collect the orders." in steps.text  # a numbered list item is not a heading


def test_markdown_headings():
    s = Source(id="DOC-Y", kind="process_document", content="# A\n\ntext a\n\n## B\n\ntext b\n")
    assert [(c.context, c.text) for c in chunk_source(s)] == [("A", "text a"), ("A > B", "text b")]


def test_unknown_kind_falls_back_to_paragraph_chunks_and_email_is_covered():
    mail = "From: a@x.invalid\nTo: b@x.invalid\nSubject: Freeze\n\nThe freeze is now 17:00.\n\nBest, A"
    chunks = chunk_source(Source(id="MAIL-1", kind="email", content=mail))
    assert len(chunks) == 1 and "Subject: Freeze" in chunks[0].text and "17:00" in chunks[0].text


def test_image_source_is_one_empty_chunk():
    assert len(chunk_source(Source(id="I", kind="image"))) == 1
