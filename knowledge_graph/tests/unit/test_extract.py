from datetime import date

from kg.graph.models import Source
from kg.ingest.chunk import Chunk, chunk_source
from kg.ingest.extract import extract_source
from kg.ingest.prompts import PROMPT_VERSION, SYSTEM, TALK, build_messages
from kg.ingest.schemas import KnownEntity
from kg.llm.fake import FakeProvider
from tests.helpers import claim

SECTION = ("The draft is built between 15:00 and 17:00. At 17:30 the tour plan is frozen and the loading list "
           "goes to the warehouse. By 18:00 the drivers see their tour in the driver app.")
DOC = Source(id="DOC-A", kind="process_document", date=date(2026, 1, 15), author="Ann Author",
             role="Process Manager", location="company-wide", content="# 4.3 Freeze\n\n" + SECTION)


def reply(*claims):
    return {"claims": [c.model_dump() for c in claims], "entities": [], "relations": []}


def test_one_section_gives_four_atomic_claims():  # T-ATOM-01
    four = [
        claim(subject_name="Plan draft", subject_kind="step", attribute="time window", value="15:00-17:00",
              value_type="time_range", passage="The draft is built between 15:00 and 17:00"),
        claim(),
        claim(subject_name="Loading list", subject_kind="thing", attribute="sent", value="at the freeze",
              value_type="text", depends_on=["Tour plan: freeze time"],
              passage="the loading list goes to the warehouse"),
        claim(subject_name="Tours", subject_kind="thing", attribute="visible by", value="18:00",
              passage="By 18:00 the drivers see their tour in the driver app"),
    ]
    out = extract_source(FakeProvider(json_reply=reply(*four)), DOC, chunk_source(DOC))
    assert [(c.subject_name, c.attribute, c.value) for c in out.claims] == [
        ("Plan draft", "time window", "15:00-17:00"), ("Tour plan", "freeze time", "17:30"),
        ("Loading list", "sent", "at the freeze"), ("Tours", "visible by", "18:00")]
    assert out.claims[2].depends_on == ["Tour plan: freeze time"] and out.dropped == []


def test_system_prompt_is_fixed_per_source_kind_and_versioned():
    talk = Source(id="INT-9", kind="interview_transcript")
    a = build_messages(DOC, Chunk(0, "one", 0, 3, context="A"), [KnownEntity("X", "step")])
    b = build_messages(DOC, Chunk(1, "two", 0, 3))
    c = build_messages(talk, Chunk(1, "two", 0, 3, speaker="Max"))
    d = build_messages(Source(id="MAIL-1", kind="email"), Chunk(0, "three", 0, 5))
    assert a[0] == b[0] == {"role": "system", "content": SYSTEM}
    assert c[0] == d[0] == {"role": "system", "content": SYSTEM + TALK}
    assert "ALLOWED KINDS" in a[1]["content"] and "- condition:" in a[1]["content"]
    assert PROMPT_VERSION == "extract-v6" and "{" not in SYSTEM.split("## Claims")[0]


def test_user_message_carries_metadata_context_and_known_entities():
    src = Source(id="INT-9", kind="interview_transcript", date=date(2026, 5, 6), author="Max Muster",
                 role="Warehouse Manager", location="Hamburg")
    chunk = Chunk(0, "Since Monday the list comes at five.", 0, 10, context="Erika: When does the list arrive?",
                  speaker="Max Muster", timestamp="02:05")
    user = build_messages(src, chunk, [KnownEntity("Loading list", "document", ("Ladeliste",))])[1]["content"]
    for expected in ("date (use as today for relative dates): 2026-05-06", "location: Hamburg",
                     "role: Warehouse Manager", "Erika: When does the list arrive?", "Speaker: Max Muster at [02:05]",
                     "- document: Loading list (also: Ladeliste)", "Since Monday the list comes at five."):
        assert expected in user


def test_chunks_run_through_the_gate_and_keep_their_chunk_index():
    src = Source(id="INT-9", kind="interview_transcript", author="Max Muster",
                 content="Erika Beispiel: Q one?\n\nMax Muster: The plan is frozen at 17:30.\n\n"
                         "Erika Beispiel: Q two?\n\nMax Muster: Bakeries here are great.")
    chunks = [Chunk(0, "The plan is frozen at 17:30.", 0, 1), Chunk(1, "Bakeries here are great.", 0, 1)]

    def llm(task, messages, schema):
        if "17:30" in messages[1]["content"]:
            return reply(claim(passage="The plan is frozen at 17:30"))
        return reply(claim(statement_type="small_talk", reason="chat", passage="Bakeries here are great"))

    out = extract_source(FakeProvider(json_reply=llm), src, chunks)
    assert [(c.chunk, c.value) for c in out.claims] == [(0, "17:30")]
    assert [(d.chunk, d.type) for d in out.dropped] == [(1, "small_talk")]


def test_empty_chunks_cost_no_call_and_image_chunks_do():
    fake = FakeProvider(json_reply=reply())
    extract_source(fake, DOC, [Chunk(0, "", 0, 0), Chunk(1, "  ", 0, 2)])
    assert fake.calls == 0
    extract_source(fake, Source(id="I", kind="image"), [Chunk(0, "", 0, 0)], images=[object()])
    assert fake.calls == 1


ROWS = [f"At {h:02d}:00 the team does the step number {h} of the operating day and records it." for h in range(8, 20)]
TABLE = Source(id="DOC-T", kind="process_document", date=date(2026, 1, 15), author="Ann Author",
               role="Process Manager", location="company-wide", content="# 4.1 Fixed points\n\n" + "\n".join(ROWS))


def dense_model(limit):
    """Answers a claim per row it is given, but cannot hold more than `limit` rows in one answer."""
    import re

    from kg.llm.base import LLMTruncated

    def model(task, messages, schema):
        rows = re.findall(r"^At \d\d:00 .*$", messages[-1]["content"], re.M)
        if len(rows) > limit:
            raise LLMTruncated("cut off")
        return reply(*[claim(subject_name=f"Step {r[3:5]}", subject_kind="step", attribute="time", value=r[3:8],
                             passage=r) for r in rows])

    return model


def test_a_chunk_too_dense_for_one_answer_is_extracted_in_halves_and_merged():  # T-GATE-15
    llm = FakeProvider(json_reply=dense_model(limit=7))
    out = extract_source(llm, TABLE, chunk_source(TABLE))
    assert [c.value for c in out.claims] == [f"{h:02d}:00" for h in range(8, 20)] and out.dropped == []
    assert llm.calls == 3  # the whole chunk, then each half


def test_halves_that_are_still_too_dense_are_cut_again_and_a_chunk_that_cannot_be_cut_fails():  # T-GATE-15
    import pytest

    from kg.llm.base import LLMTruncated

    out = extract_source(FakeProvider(json_reply=dense_model(limit=3)), TABLE, chunk_source(TABLE))
    assert len(out.claims) == 12
    with pytest.raises(LLMTruncated):
        extract_source(FakeProvider(json_reply=dense_model(limit=0)), TABLE, chunk_source(TABLE))
