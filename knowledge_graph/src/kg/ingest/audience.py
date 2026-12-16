"""Who may read a source: its `visible_to` names, matched to roles and groups with the same lookup a reader goes
through. Nothing is created for a name that matches nothing, and the report says who can read the source."""

from dataclasses import dataclass, field

from kg.graph.models import Entity, Source
from kg.graph.vocabulary import Kind, Node, Rel
from kg.ingest.names import ALL_EMPLOYEES, kind_slug, name_key
from kg.ingest.report import Audience, AudienceEntry
from kg.ingest.resolve import Mention, Resolver
from kg.permissions import AUDIENCE_KINDS, match_audience

SUGGEST_MIN = 0.6  # cosine for a "did you mean" hint; a hint never grants access
SUGGESTIONS = 2


@dataclass
class SourceAudience:
    entities: list[Entity] = field(default_factory=list)  # what the source is linked to with VISIBLE_TO
    report: Audience = field(default_factory=Audience)
    warnings: list[str] = field(default_factory=list)


def resolve_audience(resolver: Resolver, source: Source) -> SourceAudience:
    out = SourceAudience()
    for name in dict.fromkeys(n.strip() for n in source.visible_to if n.strip()):
        match = match_audience(resolver.repo, name)
        entity, how = match.entity, match.matched_by
        if entity is None and name_key(name) == name_key(ALL_EMPLOYEES):
            # the one group the code itself keeps: every role is a member of it
            entity, how = resolver.one(Mention(ALL_EMPLOYEES, Kind.GROUP), source), "exact"
        out.report.entries.append(AudienceEntry(name=name, entity=entity.name if entity else None, matched_by=how))
        if entity:
            out.entities.append(entity)
        else:
            hint = _suggest(resolver, name)
            why = "matches more than one role or group" if how == "ambiguous" else "matches no known role or group"
            out.warnings.append(f'visible_to "{name}" {why}, so it gives nobody access'
                                + (f" (did you mean {' or '.join(hint)}?)" if hint else ""))
    ids = list(dict.fromkeys(e.id for e in out.entities))
    readers = resolver.repo.members_of(ids) if ids else []
    out.report.readable_by = sorted({e.name for e in readers if kind_slug(e.kind) == Kind.ROLE})
    if out.report.entries and not out.report.readable_by:  # an empty visible_to is warned about already
        out.warnings.append("nobody can read this source: no known role is in its visible_to or in a group it names")
    return out


def link_waiting_audiences(repo) -> list[str]:
    """A source may name a role that no source has introduced yet. Once it is known, the earlier source is linked,
    so the order of upload does not decide who can read. Links are only added, by the same lookup as above."""
    linked, found, opened = repo.source_audiences(), {}, []
    for source_id, names in repo.source_audience_names().items():
        for name in names:
            if name not in found:
                found[name] = match_audience(repo, name).entity
            entity = found[name]
            if entity and entity.id not in linked.get(source_id, []):
                repo.relate(Node.SOURCE, source_id, Rel.VISIBLE_TO, Node.ENTITY, entity.id)
                linked.setdefault(source_id, []).append(entity.id)
                opened.append(f"Access: {source_id} (uploaded earlier) is now visible to {entity.name}")
    return opened


def _suggest(resolver: Resolver, name: str) -> list[str]:
    vector = resolver.embed_fn([Mention(name, Kind.ROLE).text])[0]
    near = [e.name for e, score in resolver.repo.similar_entities(vector, 10)
            if score >= SUGGEST_MIN and kind_slug(e.kind) in AUDIENCE_KINDS]
    return list(dict.fromkeys(near))[:SUGGESTIONS]
