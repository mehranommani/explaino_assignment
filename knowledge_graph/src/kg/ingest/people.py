"""People, roles and departments named in the source metadata (author, role, interviewer,
approved_by). The material is the only source of who holds which role (ADR 0009)."""

from dataclasses import dataclass

from kg.graph.models import Entity, Source
from kg.ingest.names import is_company_wide, split_person, split_role
from kg.ingest.resolve import Mention, Resolver


@dataclass
class SourcePeople:
    author: Entity | None = None
    role: Entity | None = None
    location: Entity | None = None


def _role_with_group(resolver: Resolver, text: str, source: Source) -> Entity:
    """"Process Manager (Process Office)": the role, and the department it belongs to."""
    name, group = split_role(text)
    role = resolver.one(Mention(name, "role", context=f"role of {source.author or 'the speaker'}"), source)
    resolver.ensure_company_role(role, source)
    if group:
        dept = resolver.one(Mention(group, "group"), source)
        resolver.repo.relate("Entity", role.id, "MEMBER_OF", "Entity", dept.id, source_id=source.id)
    return role


def _person_with_role(resolver: Resolver, text: str, source: Source, location: Entity | None) -> Entity:
    """"Name (Role)" or just a name."""
    name, role_text = split_person(text)
    person = resolver.one(Mention(name, "person", context="named in the source metadata"), source)
    if role_text:
        hold_role(resolver, person, _role_with_group(resolver, role_text, source), source)
    if location:
        resolver.repo.relate("Entity", person.id, "APPLIES_AT", "Entity", location.id)
    return person


def hold_role(resolver: Resolver, person: Entity, role: Entity, source: Source) -> None:
    props = {"source_id": source.id}
    if source.date:
        props["since"] = source.date
    resolver.repo.relate("Entity", person.id, "HAS_ROLE", "Entity", role.id, **props)


def register_source_people(resolver: Resolver, source: Source) -> SourcePeople:
    location = None
    if source.location and not is_company_wide(source.location):
        location = resolver.one(Mention(source.location, "location"), source)
    out = SourcePeople(location=location)
    if source.author:
        out.author = resolver.one(Mention(split_person(source.author)[0], "person",
                                          context="author or interviewee of the source"), source)
        if source.role:
            out.role = _role_with_group(resolver, source.role, source)
            hold_role(resolver, out.author, out.role, source)
        if location:
            resolver.repo.relate("Entity", out.author.id, "APPLIES_AT", "Entity", location.id)
    interviewer = source.extra.get("interviewer")
    if isinstance(interviewer, str) and interviewer.strip():
        _person_with_role(resolver, interviewer, source, None)
    if source.approved_by:
        name, role_text = split_person(source.approved_by)
        if role_text:
            _person_with_role(resolver, source.approved_by, source, None)
        else:
            role = resolver.find(name, {"role"})
            if role:
                resolver.ensure_company_role(role, source)
    return out
