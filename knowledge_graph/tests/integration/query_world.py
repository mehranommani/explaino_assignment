"""A made-up company for query tests, written by the real ingest pipeline with scripted extraction (see
scripted.py): a document, a decision, a location exception, a proposal and a dispute that only the Chief may
see, and a practice. Import `world` (and `run`) into the test module."""

import pytest

from kg.ingest.schemas import DroppedStatement
from tests.helpers import gated
from tests.integration.scripted import (
    CHIEF,
    CR_REF,
    GOVERNANCE,
    HEAD,
    LIST_TIMING,
    OWNED,
    REF,
    P,
    freeze,
    part_of,
    run,  # noqa: F401
)

DRIVER, HAMBURG, BERLIN = P + "Driver", P + "Hamburg", P + "Berlin"
OPEN, APPROVER = ["all employees"], f"{P}Hanna ({CHIEF})"
FREEZE, CUTOFF_NAME, PORT = P + "Tour freeze", P + "Order cut-off", P + "port orders"


def cutoff(value, **kw):
    return gated(subject_name=CUTOFF_NAME, subject_kind="step", attribute="cut-off time", value=value, value_type="time",
                 statement=f"Orders are cut off at {value}", **kw)


SECRET = gated(subject_name=P + "Secret plan", subject_kind="step", attribute="start", value="at the freeze",
               value_type="text", statement="The secret plan starts at the freeze", depends_on=[FREEZE + ": freeze time"])
SLIP = gated(subject_name=FREEZE, subject_kind="step", attribute="freeze slip", value="about 15 minutes late on Mondays",
             value_type="text", statement="On Mondays the tour freeze slips by about 15 minutes", statement_type="practice",
             claims_to_be_rule=False, rule_class="described practice", speaker_person=P + "Dora", speaker_role=DRIVER)


CUSTOMS = P + "Customs hold"
FLAG = gated(subject_name=CUSTOMS, subject_kind="step", attribute="handling", value="flag the container orange",
             value_type="text", statement="At a customs hold the warehouse flags the container orange",
             statement_type="practice", claims_to_be_rule=False, rule_class="described practice",
             speaker_person=P + "Dora", speaker_role=DRIVER)


def talk(text):
    return DroppedStatement(statement=text, type="small_talk", reason="not about how work is done", passage=text, chunk=0)


OPEN_TALK, SECRET_TALK = talk("the canteen near the dock is good"), talk("the Chief likes the night shift")


@pytest.fixture
def world(run):  # noqa: F811
    run("ZZ-TEST-GOV", [GOVERNANCE], kind="process_document", status="approved", date="2026-02-02", author=P + "Pia",
        role=P + "Planner", approved_by=APPROVER, location="company-wide", visible_to=OPEN)
    run("ZZ-TEST-DOC", [freeze("17:30"), LIST_TIMING, cutoff("15:00")],
        [part_of("Check", 2), part_of("Tour freeze", 3), part_of("Loading list", 4), OWNED], kind="process_document",
        status="approved", date="2026-03-01", effective_from="2026-03-01", author=P + "Pia", role=P + "Planner",
        approved_by=APPROVER, location="company-wide", visible_to=OPEN)
    run("ZZ-TEST-HEAD", [freeze("17:00", proposed_valid_from="2026-05-04", decision_refs=[REF], change_type="changes")],
        date="2026-04-21", visible_to=OPEN, dropped=[OPEN_TALK], **HEAD)
    run("ZZ-TEST-LOC", [cutoff("12:00", where=HAMBURG, for_what=[PORT], change_type="changes", proposed_valid_from="2026-05-01")],
        date="2026-04-28", visible_to=OPEN, **{**HEAD, "location": HAMBURG})  # a site is a place a source comes from
    run("ZZ-TEST-SEC", [SECRET], date="2026-05-05", visible_to=[CHIEF], dropped=[SECRET_TALK], **HEAD)
    run("ZZ-TEST-CR", [freeze("16:30", proposed_valid_from="2026-08-01", decision_refs=[CR_REF], change_type="proposes")],
        date="2026-05-10", visible_to=[CHIEF], **HEAD)
    run("ZZ-TEST-DRV", [freeze("17:30", speaker_role=DRIVER)], date="2026-05-19", author=P + "Dora", role=DRIVER,
        location=BERLIN, visible_to=[CHIEF])
    run("ZZ-TEST-PRAC", [SLIP, FLAG], date="2026-05-20", author=P + "Dora", role=DRIVER, location=BERLIN, visible_to=OPEN)
