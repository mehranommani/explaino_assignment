"""A change finds its old value under other entities and properties by meaning (ADR 0023)."""

from types import SimpleNamespace

from kg.ingest.relink import link_changes
from kg.llm.fake import FakeProvider
from tests.unit.test_decide import fact, rc


class Repo:
    def __init__(self, near, own=(), names=None):
        self.near, self.own, self.names = near, list(own), names or {}

    def get_entity(self, entity_id):
        return SimpleNamespace(name=self.names[entity_id]) if entity_id in self.names else None

    def similar_facts(self, vector, limit):
        return self.near

    def facts_about_subject(self, subject_id):
        return self.own


def elsewhere(value="14:00", **kw):
    return fact(value, subject_id="ent:step:other", attribute="request deadline", **kw)


def change(**kw):
    return rc(value="13:30", change_type="changes", statement="From July the request is by 13:30", **kw)


def judge(*relations):
    return FakeProvider({"relations": [{"n": n, "relation": r} for n, r in relations]})


def link(claim, repo, llm):
    return link_changes(llm, [claim], repo, lambda texts: [[0.0]] * len(texts), "MAIL-X")


def test_a_change_without_a_point_of_its_own_takes_the_point_of_the_old_value():
    claim, old = change(), elsewhere()
    out = link(claim, Repo([(old, 0.9)]), judge((1, "conflicts")))
    assert [(c.subject_id, c.attribute) for c in out] == [("ent:step:other", "request deadline")]


def test_a_change_that_has_its_own_point_keeps_it_and_is_copied_to_the_other():
    claim = change()
    own = fact("14:00")
    out = link(claim, Repo([(elsewhere(), 0.9)], own=[own]), judge((1, "conflicts")))
    assert [c.subject_id for c in out] == [claim.subject_id, "ent:step:other"] and out[0] is claim


def test_only_what_conflicts_is_followed():
    claim = change()
    assert link(claim, Repo([(elsewhere(), 0.9)]), judge((1, "compatible"))) == [claim]
    assert link(claim, Repo([(elsewhere(), 0.9)]), judge((1, "same"))) == [claim]


def test_far_old_wrong_or_known_facts_are_not_even_judged():
    claim = change()
    llm = judge((1, "conflicts"))
    near = [(elsewhere(), 0.5), (elsewhere(status="superseded"), 0.9), (elsewhere(kind="practice"), 0.9),
            (elsewhere("13:30"), 0.9), (elsewhere(origin_source="MAIL-X"), 0.9), (elsewhere(key="ent:location:hh"), 0.9)]
    assert link(claim, Repo(near), llm) == [claim] and llm.calls == 0


def test_a_statement_that_changes_nothing_is_left_alone():
    claim = rc(value="13:30", change_type="states")
    llm = judge((1, "conflicts"))
    assert link(claim, Repo([(elsewhere(), 0.9)]), llm) == [claim] and llm.calls == 0


COND = "ent:condition:loading-discrepancy"


def test_a_condition_the_old_statement_carries_in_its_words_does_not_make_the_change_an_exception():
    old = elsewhere("08:00", statement="The dispatcher informs customer service before 08:00 in case of a loading discrepancy.")
    claim = change(conds=(COND,))
    out = link(claim, Repo([(old, 0.9)], names={COND: "loading discrepancy"}), judge((1, "conflicts")))
    assert [(c.scope_key, c.condition_ids) for c in out] == [("company-wide", [])]


def test_a_condition_the_old_statement_does_not_mention_keeps_the_change_an_exception():
    old = elsewhere("15:00", statement="The order cut-off time is 15:00.")
    cond = "ent:condition:port-container-orders"
    claim = change(conds=(cond,))
    out = link(claim, Repo([(old, 0.9)], names={cond: "port container orders"}), judge((1, "conflicts")))
    assert [c.scope_key for c in out] == [claim.scope_key] and cond in claim.scope_key


def test_a_place_is_never_aligned_away():
    old = elsewhere("15:00", statement="The order cut-off time is 15:00 in case of a loading discrepancy.")
    claim = change(loc="ent:location:hh", conds=(COND,))
    out = link(claim, Repo([(old, 0.9)], names={COND: "loading discrepancy"}), judge((1, "conflicts")))
    assert [c.scope_key for c in out] == [claim.scope_key]
