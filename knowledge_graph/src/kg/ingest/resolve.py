"""Matching names to entities and attributes, so the same thing keeps one id. Order: exact key,
then the first name at the speaker's site, then full-text and vector candidates, then the model judge (in batches),
then create a new entity. Entities are written as soon as they are matched, one commit each, so the search indexes
already see them for the next mention."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from kg.graph.ids import entity_id
from kg.graph.models import Entity, Source
from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import Kind, Node, Rel
from kg.ingest.judge import (
    MentionCase,
    Verdict,
    judge_attributes,
    judge_entities,
    judge_question_phrase,
    source_context,
)
from kg.ingest.kinds import Kinds
from kg.ingest.lexicon import GROUP_WORDS
from kg.ingest.names import (
    ALL_EMPLOYEES,
    STRICT_KINDS,
    attribute_tokens,
    compatible,
    is_company_wide,
    kind_slug,
    name_key,
    normalise_attribute,
    split_role,
)
from kg.llm.base import LLMProvider
from kg.llm.embeddings import embed

VECTOR_MIN = 0.55  # cosine; below this a candidate is noise and the judge is not asked
AUDIENCE_MIN = 0.85  # cosine for a role or group found by meaning: access must never rest on a loose match
CANDIDATES = 5
FACTS_SHOWN = 3
_FIRST_PERSON = re.compile(r"\b(my|our|we|i|me|us|your|you)\b", re.IGNORECASE)


def good_alias(name: str, kind: str) -> bool:
    """Words that only point at something in one sentence are not names: "my hall", "we in the warehouse",
    "dispatcher" for a person."""
    if _FIRST_PERSON.search(name):
        return False
    return not (kind_slug(kind) == Kind.PERSON and name[:1].islower())


@dataclass
class Mention:
    name: str
    kind: str
    description: str = ""
    aliases: tuple[str, ...] = ()
    context: str = ""

    @property
    def key(self) -> str:
        return name_key(self.name)

    @property
    def ref(self) -> tuple[str, str]:
        kind = kind_slug(self.kind)
        return (self.key, kind if kind in STRICT_KINDS else "*")

    @property
    def text(self) -> str:
        return ". ".join(p for p in (self.name, ", ".join(self.aliases), self.description) if p)


@dataclass
class Resolver:
    repo: GraphRepository
    llm: LLMProvider
    embed_fn: Callable[[list[str]], list[list[float]]] = embed
    today: Callable[[], date] = date.today
    created: list[str] = field(default_factory=list)
    kinds: Kinds | None = None

    def __post_init__(self):
        self.kinds = self.kinds or Kinds(self.repo)

    # ---- entities -------------------------------------------------------------------------
    def resolve(self, mentions: list[Mention], source: Source) -> dict[tuple[str, str], Entity]:
        unique: dict[tuple[str, str], Mention] = {}
        for m in mentions:
            if not m.key:
                continue
            seen = unique.get(m.ref)
            if seen is None:
                unique[m.ref] = Mention(m.name, m.kind, m.description, m.aliases, m.context)
            else:
                seen.description = seen.description or m.description
                seen.aliases = tuple(dict.fromkeys([*seen.aliases, *m.aliases]))
        todo = list(unique.values())
        vectors = dict(zip((m.ref for m in todo), self.embed_fn([m.text for m in todo]) if todo else []))
        out: dict[tuple[str, str], Entity] = {}
        pending: list[tuple[Mention, list[Entity]]] = []
        for m in todo:
            found = self._exact(m) or self._person_at_site(m, source)
            if found:
                out[m.ref] = self._merge(found, m, source, vectors[m.ref])
                continue
            candidates = self._candidates(m, vectors[m.ref])
            if candidates:
                pending.append((m, candidates))
            else:
                out[m.ref] = self._create(m, source, vectors[m.ref])
        if pending:
            ctx = source_context(source)
            cases = [MentionCase(m.name, m.kind, m.description, f"{ctx}; {m.context}".strip("; "), c,
                                 {e.id: self._facts_of(e) for e in c}) for m, c in pending]
            for (m, candidates), answer in zip(pending, judge_entities(self.llm, cases)):
                match = next((c for c in candidates if answer and c.id == answer.id), None)
                if match and answer.relation == Verdict.SAME:
                    out[m.ref] = self._merge(match, m, source, vectors[m.ref])
                    continue
                out[m.ref] = self._create(m, source, vectors[m.ref])
                if match:  # a specific case keeps its own facts and is linked to its category
                    self.repo.relate(Node.ENTITY, out[m.ref].id, Rel.INSTANCE_OF, Node.ENTITY, match.id)
        return out

    def _facts_of(self, entity: Entity) -> list[str]:
        """A few statements stored about a candidate, so the judge can see what it is about."""
        facts = sorted(self.repo.facts_about_subject(entity.id), key=lambda f: f.status != "valid")
        return [" ".join(f.statement.split())[:150] for f in facts[:FACTS_SHOWN]]

    def one(self, mention: Mention, source: Source) -> Entity:
        return self.resolve([mention], source)[mention.ref]

    def find(self, name: str, kinds: set[str]) -> Entity | None:
        """Existing entity by exact key among the given kinds; never creates."""
        return next((e for e in self.repo.find_entities_by_key(name_key(name)) if kind_slug(e.kind) in kinds), None)

    def lookup(self, name: str, question: str) -> list[Entity]:
        """For questions: finds the existing entities a phrase points at, by exact key, or else by a model judge that
        reads the phrase in its question. Any kind. It never creates or changes anything. Questions use everyday words, so
        this judge is more generous than the one that merges entities."""
        key = name_key(name)
        if not key:
            return []
        if exact := self.repo.find_entities_by_key(key):
            return exact
        mention = Mention(name, Kind.THING)
        candidates = self._candidates(mention, self.embed_fn([mention.text])[0], any_kind=True)
        if not candidates:
            return []
        picked = set(judge_question_phrase(self.llm, question, name, candidates))
        return [c for c in candidates if c.id in picked]

    def _exact(self, m: Mention) -> Entity | None:
        for key in dict.fromkeys([m.key, *(name_key(a) for a in m.aliases)]):
            found = [e for e in self.repo.find_entities_by_key(key) if compatible(e.kind, m.kind)]
            if found:
                return next((e for e in found if kind_slug(e.kind) == kind_slug(m.kind)), found[0])
        return None

    def _person_at_site(self, m: Mention, source: Source) -> Entity | None:
        """"Tomasz" in a Munich source is the one Tomasz who works in Munich."""
        if kind_slug(m.kind) != Kind.PERSON or "-" in m.key or is_company_wide(source.location):
            return None
        site = self.find(source.location or "", {Kind.LOCATION})
        people = self.repo.entities_at(Kind.PERSON, site.id, m.key) if site else []
        return people[0] if len(people) == 1 else None

    def _candidates(self, m: Mention, vector: list[float], any_kind: bool = False) -> list[Entity]:
        scored: dict[str, tuple[float, Entity]] = {}
        for e, score in self.repo.similar_entities(vector, CANDIDATES):
            if score >= VECTOR_MIN and (any_kind or compatible(e.kind, m.kind)):
                scored[e.id] = (score, e)
        for e, _ in self.repo.fulltext_entities(re.findall(r"\w+", m.name), CANDIDATES):
            if any_kind or compatible(e.kind, m.kind):
                scored.setdefault(e.id, (VECTOR_MIN, e))
        ranked = sorted(scored.values(), key=lambda p: -p[0])
        return [e for _, e in ranked[:CANDIDATES]]

    def _create(self, m: Mention, source: Source, vector: list[float]) -> Entity:
        name = " ".join(m.name.split())
        kind, proposed = self.kinds.normalise(m.kind)
        entity = Entity(
            id=entity_id(kind, name), kind=kind, proposed_kind=proposed, name=name,
            aliases=[a for a in dict.fromkeys(m.aliases)
                     if name_key(a) != m.key and good_alias(a, m.kind) and not self._is_name_of_other(a, m.kind, None)],
            description=m.description, created_at=self.today(), created_by_source=source.id,
            changed_at=self.today(), changed_by_source=source.id, embedding=vector)
        self.repo.upsert_entity(entity)
        self.created.append(entity.id)
        return entity

    def _is_name_of_other(self, alias: str, kind: str, own_id: str | None) -> bool:
        """An alias must not take the own name of another entity of the same sort: two roles that both answer
        to "Transport Dispatcher" would leave a reader of that role without access."""
        key = name_key(alias)
        return any(e.id != own_id and name_key(e.name) == key and compatible(e.kind, kind)
                   for e in self.repo.find_entities_by_key(key))

    def _merge(self, entity: Entity, m: Mention, source: Source, vector: list[float]) -> Entity:
        aliases = list(entity.aliases)
        name = entity.name
        known = set(entity.keys)
        person = kind_slug(entity.kind) == Kind.PERSON
        if person:  # "Tomasz" becomes "Tomasz Wieczorek" once the full name is seen
            if set(name_key(name).split("-")) < set(m.key.split("-")):
                name = " ".join(m.name.split())
        for n in [m.name, *m.aliases]:
            first_name_only = person and "-" not in name_key(n) and "-" in name_key(name)
            if (name_key(n) not in known and name_key(n) != name_key(name) and not first_name_only
                    and good_alias(n, entity.kind) and not self._is_name_of_other(n, entity.kind, entity.id)):
                aliases.append(" ".join(n.split()))  # a bare first name is ambiguous: never an alias
                known.add(name_key(n))
        description = entity.description or m.description
        kind, proposed = self.kinds.normalise(m.kind)
        better_kind = entity.kind == Kind.THING and kind != Kind.THING and proposed is None
        if name == entity.name and aliases == entity.aliases and description == entity.description and not better_kind:
            return entity
        updated = entity.model_copy(update=dict(
            kind=kind if better_kind else entity.kind, proposed_kind=None if better_kind else entity.proposed_kind,
            name=name, aliases=list(dict.fromkeys(aliases)), description=description,
            changed_at=self.today(), changed_by_source=source.id))
        updated = Entity(**updated.model_dump())
        updated.embedding = self.embed_fn([Mention(updated.name, updated.kind, updated.description,
                                                   tuple(updated.aliases)).text])[0]
        self.repo.upsert_entity(updated)
        return updated

    # ---- audiences (visible_to) and company roles ----------------------------------------------
    def find_audience(self, name: str) -> Entity | None:
        """An existing role or group a name means, for access and governance. It never creates anything. Exact name or
        alias first (a role before a group of the same name); else by meaning, only when a candidate is very similar
        and the judge says it is the same; else None, so an unknown name grants nothing."""
        role_name = split_role(name)[0]
        found = [e for e in self.repo.find_entities_by_key(name_key(role_name))
                 if kind_slug(e.kind) in (Kind.ROLE, Kind.GROUP)]
        if found:
            return next((e for e in found if kind_slug(e.kind) == Kind.ROLE), found[0])
        mention = Mention(role_name, Kind.ROLE)
        candidates = [e for e, score in self.repo.similar_entities(self.embed_fn([mention.text])[0], CANDIDATES)
                      if score >= AUDIENCE_MIN and kind_slug(e.kind) in (Kind.ROLE, Kind.GROUP)]
        if not candidates:
            return None
        (answer,) = judge_entities(self.llm, [MentionCase(role_name, Kind.ROLE, "", "a role or group named in a "
                                                          "permission or a governance rule", candidates)])
        if answer is None or answer.relation != Verdict.SAME:
            return None
        return next(c for c in candidates if c.id == answer.id)

    def audience(self, name: str, source: Source) -> Entity:
        """A role or group named in visible_to. Exact match only; unknown names become a group if
        they read like one ("all employees", "Process Office"), else a role."""
        found = self.find(name, {Kind.ROLE, Kind.GROUP})
        if found:
            return found
        kind = Kind.GROUP if GROUP_WORDS.search(name) else Kind.ROLE
        entity = self.one(Mention(name, kind), source)
        if kind == Kind.ROLE:
            self.ensure_company_role(entity, source)
        return entity

    def ensure_company_role(self, role: Entity, source: Source) -> None:
        """Every role of the company is a member of "all employees"."""
        everyone = self.find(ALL_EMPLOYEES, {Kind.GROUP}) or self.one(Mention(ALL_EMPLOYEES, Kind.GROUP), source)
        self.repo.relate(Node.ENTITY, role.id, Rel.MEMBER_OF, Node.ENTITY, everyone.id, source_id=source.id)

    # ---- attributes ---------------------------------------------------------------------------
    def resolve_attributes(self, requests: list[tuple[str, str, str]]) -> dict[tuple[str, str], str]:
        """(subject id, subject name, attribute) -> the spelling already used on that subject, if the
        attribute means the same, else the normalised new spelling."""
        out: dict[tuple[str, str], str] = {}
        stored: dict[str, list[str]] = {}
        pending: list[tuple[tuple[str, str], str, str, list[str]]] = []
        for sid, sname, attr in dict.fromkeys(requests):
            existing = stored.setdefault(sid, self.repo.attributes_of(sid))
            norm = normalise_attribute(attr)
            hit = (next((e for e in existing if normalise_attribute(e) == norm), None)
                   or next((e for e in existing if attribute_tokens(e) == attribute_tokens(attr)), None))
            if hit:
                out[(sid, attr)] = hit
            elif existing:
                pending.append(((sid, attr), sname, norm, list(existing)))
            else:
                out[(sid, attr)] = norm
                existing.append(norm)
        if pending:
            answers = judge_attributes(self.llm, [(s, n, ex) for _, s, n, ex in pending])
            for ((sid, attr), _, norm, _), match in zip(pending, answers):
                out[(sid, attr)] = match or norm
        return out
