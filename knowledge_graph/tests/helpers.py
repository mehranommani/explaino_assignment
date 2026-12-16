"""Shared builders for tests."""

from kg.ingest.schemas import Claim, ExtractedClaim


def claim(**kw) -> ExtractedClaim:
    base = dict(statement="s", subject_name="Tour plan", subject_kind="process", attribute="freeze time",
                value="17:30", value_type="time", where="company-wide", for_what=[], statement_type="rule",
                reason="stated as a rule", claims_to_be_rule=True, rule_class="company-wide rule",
                speaker_person=None, speaker_role=None, date_phrase=None, proposed_valid_from=None,
                precision="unknown", decision_refs=[], change_type="states", principle="", change_way=None, depends_on=[],
                list_item=False,
                passage="At 17:30 the tour plan is frozen", confidence=0.9)
    return ExtractedClaim(**{**base, **kw})


def gated(**kw) -> Claim:
    """A claim as it leaves the gate."""
    return Claim(**claim(**kw).model_dump(), chunk=0)
