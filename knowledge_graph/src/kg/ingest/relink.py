"""Finding the old value of a change. A change names the thing in its own words ("vehicle request
deadline"), but the graph may hold the old value under other names, because one sentence is often filed under
several entities. Without this step the change would open a new point and replace nothing.

So: find the facts that say the old value, by meaning. The model judges the wording. The code points a copy of the
claim at each place where one conflicts, and the normal decision (authority, dates, replacement) runs there."""

from collections.abc import Callable
from dataclasses import replace

from kg.graph.ids import COMPANY_WIDE, normalise_value
from kg.graph.models import Fact
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import FactStatus
from kg.ingest.names import name_key
from kg.ingest.overlap import _parts, relations
from kg.ingest.resolve_source import ResolvedClaim
from kg.llm.base import LLMProvider

STEM = 5
POOL = 30
MIN_SCORE = 0.75  # the index score is (1 + cosine) / 2
MAX_POINTS = 6


def _candidates(rc: ResolvedClaim, near: list[tuple[Fact, float]], source_id: str,
                stated: set[str] | None = None) -> list[Fact]:
    out = []
    for f, score in near:
        if (score < MIN_SCORE or f.status != FactStatus.VALID or f.kind != "rule"
                or (f.origin_source == source_id and (stated is None or f.id in stated))
                or not _parts(f.scope_key) <= _parts(rc.scope_key)):
            continue
        if normalise_value(f.value, f.value_type) == normalise_value(rc.claim.value, rc.claim.value_type):
            continue
        out.append(f)
    return out


def _old_values(llm: LLMProvider, rc: ResolvedClaim, found: list[Fact]) -> dict[tuple[str, str], list[Fact]]:
    """The facts the model takes for the old value of what the claim changes, by point (subject, property)."""
    verdict = relations(llm, rc, found, across=True)
    points: dict[tuple[str, str], list[Fact]] = {}
    for f in found:  # nearest first
        if verdict.get(f.id) == "conflicts":
            points.setdefault((f.subject_id, f.attribute), []).append(f)
    return points


def _conditions(scope_key: str) -> set[str]:
    return {p for p in scope_key.split("|") if p != COMPANY_WIDE and not p.startswith("ent:location:")}


def _stems(text: str) -> set[str]:
    return {w[:STEM] for w in name_key(text).split("-") if len(w) >= 4}


def _aligned(rc: ResolvedClaim, old: Fact, repo: GraphRepository) -> ResolvedClaim:
    """Puts the claim at the scope of the old fact when the claim only adds conditions that the old statement already
    carries in its words (like "in case of a loading discrepancy"). Sources file the same sentence with and without
    that condition. A condition the old fact does not mention ("port container orders") makes the claim an exception,
    as before."""
    extra = _conditions(rc.scope_key) - _conditions(old.scope_key)
    if (not extra or _parts(old.scope_key) - _conditions(old.scope_key) != _parts(rc.scope_key) - _conditions(rc.scope_key)
            or not _conditions(old.scope_key) <= _conditions(rc.scope_key)):
        return rc
    words = _stems(old.statement)
    for cond in extra:
        entity = repo.get_entity(cond)
        need = _stems(entity.name) if entity else {"?"}
        if len(need & words) * 2 < len(need):
            return rc
    keep = [c for c in rc.condition_ids if c not in extra]
    return replace(rc, scope_key=old.scope_key, scope=old.scope, condition_ids=keep)


def link_changes(llm: LLMProvider, claims: list[ResolvedClaim], repo: GraphRepository, embed_fn: Callable,
                 source_id: str, stated: set[str] | None = None) -> list[ResolvedClaim]:
    """The claims, with each change that finds its old value elsewhere moved to or copied onto that point."""
    changes = [rc for rc in claims if rc.claim.change_type == "changes" and rc.claim.kind == "rule"]
    if not changes:
        return claims
    out = list(claims)
    for rc, vector in zip(changes, embed_fn([rc.claim.statement for rc in changes]), strict=True):
        found = _candidates(rc, repo.similar_facts(vector, POOL), source_id, stated)
        points = _old_values(llm, rc, found) if found else {}
        if not points:
            continue
        own = (rc.subject_id, rc.attribute)
        held = own in points or any((f.subject_id, f.attribute) == own and f.status == FactStatus.VALID
                                    for f in repo.facts_about_subject(rc.subject_id))
        rc.conflicts_with = frozenset(f.id for f in points.get(own, []))
        copies = [replace(_aligned(rc, points[s, a][0], repo), subject_id=s, attribute=a, same_as=frozenset(),
                          compatible_with=frozenset(), conflicts_with=frozenset(f.id for f in points[s, a]))
                  for s, a in [p for p in points if p != own][:MAX_POINTS]]
        if not held and copies:  # the claim itself opens no point of its own: it takes the nearest one
            first, *copies = copies
            out[next(i for i, x in enumerate(out) if x is rc)] = first
        out += copies
    return out
