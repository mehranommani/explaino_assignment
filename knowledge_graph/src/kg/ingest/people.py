"""People, roles and departments named in the source's own fields (author, role, interviewer,
approved_by). The sources are the only place that says who holds which role."""

from dataclasses import dataclass

from kg.graph.models import Entity, Source
from kg.graph.vocabulary import Kind, Node, Rel
from kg.ingest.names import is_company_wide, name_key, split_person, split_role
from kg.ingest.resolve import Mention, Resolver


@dataclass
class SourcePeople:
    author: Entity | None = None
    role: Entity | None = None
    location: Entity | None = None
    approver_role: Entity | None = None


def _role_with_group(resolver: Resolver, text: str, source: Source) -> Entity:
    """"Process Manager (Process Office)": the role, and the department it belongs to."""
    name, group = split_role(text)
    role = resolver.one(Mention(name, Kind.ROLE, context=f"role of {source.author or 'the speaker'}"), source)
    resolver.ensure_company_role(role, source)
    if group:
        dept = resolver.one(Mention(group, Kind.GROUP), source)
        resolver.repo.relate(Node.ENTITY, role.id, Rel.MEMBER_OF, Node.ENTITY, dept.id, source_id=source.id)
    return role


def _person_with_role(resolver: Resolver, text: str, source: Source, location: Entity | None) -> Entity:
    """"Name (Role)" or just a name."""
    name, role_text = split_person(text)
    person = resolver.one(Mention(name, Kind.PERSON, context="named in the source metadata"), source)
    if role_text:
        hold_role(resolver, person, _role_with_group(resolver, role_text, source), source)
    if location:
        resolver.repo.relate(Node.ENTITY, person.id, Rel.APPLIES_AT, Node.ENTITY, location.id)
    return person


def hold_role(resolver: Resolver, person: Entity, role: Entity, source: Source) -> None:
    props = {"source_id": source.id}
    if source.date:
        props["since"] = source.date
    resolver.repo.relate(Node.ENTITY, person.id, Rel.HAS_ROLE, Node.ENTITY, role.id, **props)


def _role_meant(resolver: Resolver, name: str) -> Entity | None:
    """An approver written without a role: the one role that person is known to hold, else a role of that name.
    A person with several roles is not guessed."""
    person = resolver.find(name, {Kind.PERSON})
    if person:
        held = [resolver.repo.get_entity(n["id"]) for n in resolver.repo.traverse(Node.ENTITY, person.id, Rel.HAS_ROLE)]
        roles = [r for r in held if r and name_key(r.name) != name_key(person.name)]  # a name is not a role
        if roles:
            return roles[0] if len(roles) == 1 else None
    return resolver.find(name, {Kind.ROLE})


def register_source_people(resolver: Resolver, source: Source) -> SourcePeople:
    location = None
    if source.location and not is_company_wide(source.location):
        location = resolver.one(Mention(source.location, Kind.LOCATION), source)
    out = SourcePeople(location=location)
    if source.author:
        out.author = resolver.one(Mention(split_person(source.author)[0], Kind.PERSON,
                                          context="author or interviewee of the source"), source)
        if source.role:
            out.role = _role_with_group(resolver, source.role, source)
            hold_role(resolver, out.author, out.role, source)
        if location:
            resolver.repo.relate(Node.ENTITY, out.author.id, Rel.APPLIES_AT, Node.ENTITY, location.id)
    interviewer = source.extra.get("interviewer")
    if isinstance(interviewer, str) and interviewer.strip():
        _person_with_role(resolver, interviewer, source, None)
    if source.approved_by:
        name, role_text = split_person(source.approved_by)
        if role_text:
            _person_with_role(resolver, source.approved_by, source, None)
            out.approver_role = resolver.find(split_role(role_text)[0], {Kind.ROLE})
        else:
            role = _role_meant(resolver, name)
            if role:
                resolver.ensure_company_role(role, source)
                out.approver_role = role
    return out
