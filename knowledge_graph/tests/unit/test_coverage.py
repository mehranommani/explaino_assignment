"""Every sentence of a chunk is cited by a claim, a relation or a left-out entry; a skipped one is asked again
once, and what is still missing is reported."""

from kg.graph.models import Source
from kg.ingest.chunk import Chunk
from kg.ingest.coverage import check, sentences
from kg.ingest.extract import extract_covered, extract_source
from kg.ingest.gate import Gate
from kg.ingest.schemas import ChunkExtraction, LeftOut
from kg.llm.fake import FakeProvider
from tests.helpers import claim

TEXT = """Before the freeze the dispatcher checks the plan.
At 17:30 the tour plan is frozen. The loading list then goes to the warehouse.

Reason.

- Every tour has a driver and a vehicle;
- every P1 order is on a tour.

| Time | What happens | Who |
| --- | --- | --- |
| 18:00 | Tours are visible in the driver app | Truck Driver |
"""


def test_sentences_list_items_and_table_rows_are_statements_but_headers_and_labels_are_not():
    assert sentences("# 7.5 The freeze\n\n" + TEXT) == [
        "Before the freeze the dispatcher checks the plan.",
        "At 17:30 the tour plan is frozen.",
        "The loading list then goes to the warehouse.",
        "- Every tour has a driver and a vehicle;",
        "- every P1 order is on a tour.",
        "| 18:00 | Tours are visible in the driver app | Truck Driver |",
    ]


def test_a_sentence_counts_as_cited_when_a_passage_quotes_part_of_it():
    cov = check(TEXT, ["the tour plan is frozen", "| 18:00 | Tours are visible in the driver app",
                       "Before the freeze the dispatcher checks", "Every tour has a driver",
                       "every P1 order is on"])
    assert cov.missing == ["The loading list then goes to the warehouse."]
    assert (cov.sentences, cov.covered) == (6, 5)
    assert cov.as_dict()["share"] == round(5 / 6, 3)


SECTION = "At 17:30 the tour plan is frozen. Drivers see their tours by 18:00 in the app."
SRC = Source(id="DOC-C", kind="process_document", content=SECTION)
CHUNK = Chunk(0, SECTION, 0, len(SECTION))
FROZEN = claim()  # passage "At 17:30 the tour plan is frozen"
VISIBLE = claim(attribute="visible by", value="18:00", passage="Drivers see their tours by 18:00")


def _reply(*claims, left_out=()):
    return ChunkExtraction(claims=list(claims), entities=[], relations=[], left_out=list(left_out)).model_dump()


def test_a_skipped_sentence_is_asked_again_alone_and_then_counts():
    asked = []

    def model(task, messages, schema):
        asked.append(messages[-1]["content"].split("CHUNK\n", 1)[1])
        return _reply(FROZEN) if len(asked) == 1 else _reply(VISIBLE)

    extraction, cov = extract_covered(FakeProvider(json_reply=model), SRC, CHUNK)
    assert asked == [SECTION, "Drivers see their tours by 18:00 in the app."]
    assert [c.value for c in extraction.claims] == ["17:30", "18:00"] and cov.missing == []


def test_a_sentence_still_missing_after_the_second_ask_is_reported_not_guessed():
    fake = FakeProvider(json_reply=lambda t, m, s: _reply(FROZEN))
    out = extract_source(fake, SRC, [CHUNK])
    assert fake.calls == 2
    assert out.coverage.missing == ["Drivers see their tours by 18:00 in the app."]
    assert out.coverage.as_dict()["share"] == 0.5


def test_a_left_out_sentence_counts_as_accounted_for_and_is_logged_with_its_reason():
    fake = FakeProvider(json_reply=_reply(FROZEN, left_out=[LeftOut(passage="Drivers see their tours by 18:00",
                                                                     reason="a test reason")]))
    out = extract_source(fake, SRC, [CHUNK])
    assert fake.calls == 1 and out.coverage.missing == []
    assert [(d.type, d.reason) for d in out.dropped] == [("left_out", "a test reason")]


def test_the_gate_logs_left_out_entries():
    ext = ChunkExtraction(claims=[], entities=[], relations=[], left_out=[LeftOut(passage="p", reason="r")])
    assert [(d.type, d.passage, d.chunk) for d in Gate(SRC).apply(ext, 3)[3]] == [("left_out", "p", 3)]
