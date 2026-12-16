"""The PDF reader keeps table rows whole and finds headings by font size, not by text patterns."""

import pytest
from fpdf import FPDF

from kg.ingest.parse import parse_file
from kg.ingest.pdf import PdfError, markdown_table, read_pdf

META = [("id", "DOC-T"), ("type", "process_document"), ("title", ("Test procedures with a title long enough "
        "to wrap over two lines of the metadata table")), ("date", "2026-06-01"), ("visible_to", "all employees")]


def _doc() -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 19)
    pdf.cell(0, 10, "Test procedures", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=9)
    with pdf.table(col_widths=(30, 120), first_row_as_headings=False) as table:
        for key, value in META:
            table.row((key, value))
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, "1. Fleet", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(0, 5, "The locations and their fleets.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    with pdf.table(col_widths=(30, 60, 25)) as table:
        table.row(("Location", "Focus", "Fleet"))
        table.row(("Kiel (depot)", "frozen food, island ferry tours, small workshop next to the harbour",
                   "12 vehicles, 1 reserve"))
        table.row(("Window", "draft is built", "15:00-17:00 daily"))
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 11.5)
    pdf.cell(0, 8, "1.1 Breakdowns", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 10)
    pdf.multi_cell(80, 5, "2. Chilled goods must be moved within 90 minutes. If that is not achieved, "
                   "QA is informed.", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.ln(3)
    pdf.multi_cell(0, 5, "Body text after the list, long enough to set the body size of the page. " * 4,
                   new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(-20)
    pdf.cell(0, 5, "1 / 1")
    return bytes(pdf.output())


@pytest.fixture(scope="module")
def doc():
    return read_pdf(_doc(), {k for k, _ in META})


def test_metadata_comes_from_the_key_value_table_and_is_not_body(doc):
    assert doc.metadata["id"] == "DOC-T" and doc.metadata["title"].endswith("of the metadata table")
    assert "DOC-T" not in doc.body and "Test procedures" not in doc.body


def test_a_table_row_is_one_markdown_line_with_its_wrapped_cells_joined(doc):
    lines = doc.body.splitlines()
    assert "| Location | Focus | Fleet |" in lines
    row = next(ln for ln in lines if ln.startswith("| Kiel"))
    assert row == ("| Kiel (depot) | frozen food, island ferry tours, small workshop next to the harbour "
                   "| 12 vehicles, 1 reserve |")


def test_headings_come_from_font_size_and_a_bold_numbered_sentence_stays_text(doc):
    headings = [ln for ln in doc.body.splitlines() if ln.startswith("#")]
    assert headings == ["# 1. Fleet", "## 1.1 Breakdowns"]
    assert "2. Chilled goods must be moved within 90 minutes." in doc.body.replace("\n", " ")


def test_page_footer_is_dropped(doc):
    assert "1 / 1" not in doc.body


def test_parse_file_uses_the_table_metadata():
    s = parse_file("DOC-T.pdf", _doc()).source
    assert (s.id, s.kind, s.visible_to) == ("DOC-T", "process_document", ["all employees"])
    assert s.content.startswith("# 1. Fleet")


def test_markdown_table_pads_short_rows_and_escapes_pipes():
    assert markdown_table([["a", "b"], ["x|y"]]) == "| a | b |\n| --- | --- |\n| x\\|y |  |"


def test_a_broken_file_is_a_clear_error():
    with pytest.raises(PdfError, match="cannot read PDF"):
        read_pdf(b"not a pdf")
