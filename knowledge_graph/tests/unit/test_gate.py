import pytest

from kg.graph.models import Source
from kg.ingest.gate import IMAGE_CONFIDENCE_CAP, Gate, normalise_text, passage_in
from kg.ingest.schemas import ChunkExtraction, ExtractedEntity, ExtractedRelation
from tests.helpers import claim

CONTENT = (
    "The draft is built between 15:00 and 17:00. At 17:30 the tour plan is frozen and the loading list goes to\n"
    "the warehouse. By 18:00 the drivers see their tour in the driver app.\n"
    "Example: Bluebell Gardening GmbH enters an order at 15:30, so it is planned for the day after next.\n"
    "Had the quote been above 2,000 EUR, the Head of Logistics would have had to approve it.\n"
    "Last winter Karl\u2019s truck broke down near Passau. The bakery on the corner is much better.\n"
)
SRC = Source(id="DOC-T", kind="process_document", author="Ann Author", role="Process Manager", content=CONTENT)


def run(claims, entities=(), relations=(), gate=None):
    return (gate or Gate(SRC)).apply(ChunkExtraction(claims=list(claims), entities=list(entities),
                                                      relations=list(relations)), chunk=0)


@pytest.mark.parametrize("type_, passage", [
    ("example", "Example: Bluebell Gardening GmbH enters an order at 15:30"),
    ("counterfactual", "Had the quote been above 2,000 EUR, the Head of Logistics would have had to approve it"),  # 02
    ("small_talk", "The bakery on the corner is much better"),                                       # 03
    ("anecdote", "Last winter Karl's truck broke down near Passau"),                                 # 04
    ("commentary", "The bakery on the corner is much better"),
])
def test_noise_is_dropped_with_its_type_and_logged(type_, passage):
    claims, _, _, dropped = run([claim(statement_type=type_, reason="why", passage=passage, subject_kind="x")])
    assert claims == []
    assert [(d.type, d.reason, d.passage) for d in dropped] == [(type_, "why", passage)]


def test_example_customer_does_not_become_an_entity():
    bluebell = ExtractedEntity(name="Bluebell Gardening GmbH", kind="customer", description="", aliases=[])
    freeze = ExtractedEntity(name="Tour plan", kind="process", description="", aliases=[])
    ex = claim(statement_type="example", subject_name="Bluebell Gardening GmbH", subject_kind="customer",
               passage="Example: Bluebell Gardening GmbH enters an order at 15:30")
    _, entities, _, _ = run([ex, claim()], [bluebell, freeze])
    assert [e.name for e in entities] == ["Tour plan"]


def test_entity_named_only_inside_an_example_is_removed_even_if_not_its_subject():
    ex = claim(statement_type="example", subject_name="Order", subject_kind="process",
               statement="Bluebell Gardening GmbH enters an order at 15:30",
               passage="Example: Bluebell Gardening GmbH enters an order at 15:30")
    bluebell = ExtractedEntity(name="Bluebell Gardening GmbH", kind="customer", description="", aliases=[])
    _, entities, _, _ = run([ex, claim()], [bluebell])
    assert entities == []


def test_passage_must_occur_in_the_source_a_fake_one_is_dropped():
    good, fake = claim(), claim(passage="At 19:00 the tour plan is frozen")
    claims, _, _, dropped = run([good, fake])
    assert len(claims) == 1 and claims[0].passage == good.passage
    assert [(d.type, d.passage) for d in dropped] == [("unverified", fake.passage)]


def test_every_kept_claim_and_relation_passage_is_in_the_source():
    rel = ExtractedRelation(from_name="Tour plan", from_kind="process", relation="OWNED_BY", to_name="Dispatch",
                            to_kind="role", order=None, passage="made up sentence")
    claims, _, relations, dropped = run([claim()], relations=[rel])
    assert relations == [] and dropped[0].type == "unverified"
    assert all(passage_in(c.passage, normalise_text(CONTENT)) for c in claims)


def test_relations_derivable_from_metadata_are_skipped_without_noise():
    src = Source(id="INT-T", kind="interview_transcript", author="Ann Author", role="Dispatcher",
                 location="Hamburg", content=CONTENT)
    rels = [ExtractedRelation(from_name="Ann Author", from_kind="person", relation="HAS_ROLE", to_name="Dispatcher",
                              to_kind="role", order=None, passage="Ann is a dispatcher"),
            ExtractedRelation(from_name="Night shift", from_kind="step", relation="APPLIES_AT", to_name="hamburg",
                              to_kind="location", order=None, passage="the night shift in Hamburg"),
            ExtractedRelation(from_name="Night shift", from_kind="step", relation="OWNED_BY", to_name="Lead",
                              to_kind="role", order=None, passage="the lead owns it")]
    _, _, relations, dropped = run([], relations=rels, gate=Gate(src))
    assert relations == [] and [d.statement for d in dropped] == ["Night shift OWNED_BY Lead"]


def test_passage_matching_ignores_wrapping_quotes_dashes_case_and_ellipsis():
    text = normalise_text(CONTENT)
    assert passage_in("the loading list goes to the warehouse", text)  # wrapped over a line break
    assert passage_in("Karl's truck broke down", text)  # curly vs straight apostrophe
    assert passage_in("AT 17:30 the tour plan ... the loading list goes", text)
    assert not passage_in("the loading list goes ... At 17:30", text)  # order matters
    assert not passage_in("", text)


def test_subject_kind_must_be_known_or_described():
    odd = claim(subject_kind="mood", subject_name="Weather")
    _, _, _, dropped = run([odd])
    assert dropped[0].type == "unanchored"
    described = ExtractedEntity(name="Weather", kind="mood", description="x", aliases=[])
    assert run([odd], [described])[3][0].type == "unanchored"  # too short to tie it to operations
    described.description = "Affects whether the night shuttle runs on icy roads."
    assert run([odd], [described])[0] != []
    assert run([odd], gate=Gate(SRC, known_kinds={"Mood"}))[0] != []  # a kind already in the graph


def test_incomplete_claims_are_logged_not_kept():
    _, _, _, dropped = run([claim(value=" ")])
    assert dropped[0].type == "incomplete"


def test_speaker_defaults_to_the_source_author_and_kind_follows_statement_type():
    claims, *_ = run([claim(), claim(statement_type="practice", claims_to_be_rule=False, value="17:45",
                                    speaker_person="Bob", speaker_role="Driver")])
    assert (claims[0].speaker_person, claims[0].speaker_role, claims[0].kind) == ("Ann Author", "Process Manager", "rule")
    assert (claims[1].speaker_person, claims[1].kind) == ("Bob", "practice")


def test_image_source_skips_passage_check_and_caps_confidence():
    img = Source(id="IMG-1", kind="image")
    claims, _, _, dropped = run([claim(passage="top left: a box saying freeze 17:30", confidence=0.95)],
                                gate=Gate(img, has_images=True))
    assert dropped == [] and claims[0].confidence == IMAGE_CONFIDENCE_CAP


def test_a_relation_may_cite_the_section_heading_it_sits_under():
    src = Source(id="DOC-H", kind="process_document", content="4 The operating day\n\n4.1 Fixed points of the cycle\n\n13:00 call")
    under = dict(from_name="Call", from_kind="step", relation="PART_OF", to_name="Operating day", to_kind="process", order=None)
    ok = ExtractedRelation(**under, passage="Section: 4 The operating day > 4.1 Fixed points of the cycle")
    fake = ExtractedRelation(**under, passage="Section: 4 The operating day > 9.9 A heading nobody wrote")
    _, _, relations, dropped = run([], relations=[ok, fake], gate=Gate(src))
    assert len(relations) == 1 and [d.type for d in dropped] == ["unverified"]


LAYOUT = ("Kiel             frozen food, island ferry tours,                    12 vehicles, 1\n"
          "(depot)          small workshop                                      reserve\n")


def test_a_passage_split_by_layout_is_found_word_by_word_in_order():
    text = normalise_text(LAYOUT)
    assert passage_in("Kiel ... 12 vehicles, 1 reserve", text)
    assert passage_in("12 vehicles, 1 reserve", text)


def test_an_invented_or_reordered_passage_still_fails():
    text = normalise_text(LAYOUT)
    assert not passage_in("12 vehicles, 5 reserve", text)
    assert not passage_in("Kiel has 50 vehicles", text)
    assert not passage_in("reserve 1 vehicles 12", text)


def test_words_too_far_apart_are_not_one_passage():
    text = normalise_text("alpha " + "filler " * 20 + "beta")
    assert not passage_in("alpha beta", text)


def test_a_copied_section_label_is_ignored():
    src = Source(id="DOC-L", kind="process_document", content="At 17:30 the tour plan is frozen.")
    c = claim(passage="Section: 7 Planning > 7.5 The freeze\nAt 17:30 the tour plan is frozen.")
    kept, _, _, dropped = Gate(src).apply(ChunkExtraction(claims=[c], entities=[], relations=[]), 0, "7 Planning > 7.5 The freeze")
    assert kept and not dropped
