import base64

import pytest
from fpdf import FPDF

from kg.ingest.parse import ParseError, from_json, from_markdown, parse_file

META = {"source_id": "INT-09", "type": "interview_transcript", "title": "Test interview",
        "date": "2026-06-01", "location": "Hamburg", "interviewee": "Max Muster", "role": "Dispatcher",
        "interviewer": "Erika Beispiel (Process Manager)", "visible_to": "Head of Logistics, Process Office"}


def test_json_maps_aliases_dates_and_visible_to():
    s = from_json({**META, "content": "  Hello.  "}).source
    assert (s.id, s.kind, s.author, s.content) == ("INT-09", "interview_transcript", "Max Muster", "Hello.")
    assert str(s.date) == "2026-06-01"
    assert s.visible_to == ["Head of Logistics", "Process Office"]
    assert s.extra == {"interviewer": "Erika Beispiel (Process Manager)"}
    assert s.content_hash


def test_unknown_fields_are_kept_not_lost_and_missing_visible_to_is_empty():
    s = from_json({"id": "X-1", "kind": "email", "content": "Hi", "subject": "Hello", "cc": ["a"]}).source
    assert s.extra == {"subject": "Hello", "cc": ["a"]}
    assert s.visible_to == []


@pytest.mark.parametrize("payload, message", [
    ({"id": "X", "kind": "email", "content": ""}, "content is empty"),
    ({"kind": "email", "content": "x"}, "needs an id"),
    ({"id": "X", "kind": "email", "content": "x", "date": "12.06.2026"}, "date"),
])
def test_bad_json_is_a_clear_error(payload, message):
    with pytest.raises(ParseError, match=message):
        from_json(payload)


def test_markdown_and_json_give_the_same_source():
    md = ("---\nid: INT-09\ntype: interview_transcript\ntitle: Test interview\ndate: 2026-06-01\n"
          "location: Hamburg\ninterviewee: Max Muster\nrole: Dispatcher\n"
          "interviewer: Erika Beispiel (Process Manager)\nvisible_to: Head of Logistics, Process Office\n---\n\nHello.\n")
    a, b = from_markdown(md).source, from_json({**META, "content": "Hello."}).source
    assert a == b


def test_markdown_without_front_matter_is_refused():
    with pytest.raises(ParseError, match="front matter"):
        from_markdown("# just text")


def test_hash_changes_with_content_metadata_or_image_but_not_with_whitespace_padding():
    base = from_json({**META, "content": "Hello."}).source.content_hash
    assert base == from_json({**META, "content": "Hello.\n"}).source.content_hash
    assert base != from_json({**META, "content": "Hello!"}).source.content_hash
    assert base != from_json({**META, "visible_to": "all employees", "content": "Hello."}).source.content_hash


def test_image_source_has_no_text_and_keeps_the_bytes():
    png = b"\x89PNG-fake"
    p = parse_file("sketch.PNG", png, {"id": "IMG-1", "date": "2026-07-01", "visible_to": "all employees"})
    assert p.source.kind == "image" and p.source.content == "" and p.images[0].data == png
    j = from_json({"id": "IMG-2", "kind": "image", "image_base64": base64.b64encode(png).decode()})
    assert j.images[0].data == png


def test_unsupported_extension_is_refused():
    with pytest.raises(ParseError, match="unsupported"):
        parse_file("data.xlsx", b"")


def _pdf(rows: list[tuple[str, str]], body: list[str]) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 8, "Interview: Test", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    for key, value in rows:
        pdf.cell(45, 8, key)
        pdf.multi_cell(0, 8, value, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
    pdf.ln(4)
    for para in body:
        pdf.multi_cell(0, 6, para, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)
    pdf.set_y(-20)
    pdf.cell(0, 5, "1 / 1")
    return bytes(pdf.output())


def test_pdf_metadata_block_body_and_page_footer():
    data = _pdf([("id", "INT-09"), ("type", "interview_transcript"), ("date", "2026-06-01"),
                 ("interviewee", "Max Muster"), ("role", "Dispatcher"),
                 ("visible_to", "Head of Logistics, Process Office")],
                ["Erika Beispiel: First question.", "Max Muster: First answer."])
    s = parse_file("INT-09.pdf", data).source
    assert (s.id, s.kind, s.author, s.role) == ("INT-09", "interview_transcript", "Max Muster", "Dispatcher")
    assert s.visible_to == ["Head of Logistics", "Process Office"]
    assert s.content.startswith("Erika Beispiel: First question.") and "1 / 1" not in s.content
    assert "Max Muster: First answer." in s.content


def test_pdf_without_metadata_is_refused():
    with pytest.raises(ParseError, match="metadata"):
        parse_file("x.pdf", _pdf([], ["Just a paragraph."]))
    with pytest.raises(ParseError, match="cannot read PDF"):
        parse_file("x.pdf", b"not a pdf")
