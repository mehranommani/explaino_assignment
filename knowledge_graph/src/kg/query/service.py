"""POST /query: reader -> understand (model) -> find and filter -> time, place, sorting -> write the
answer (model) -> check. The answer text is the model's paragraph on the rules in force, plus open points worded by
code. `facts` holds the rules the paragraph cites. `open_points` holds everything disputed, pending or practice that
touches the question. Nothing the reader may not see reaches the model or the response."""

import datetime as dt
from collections.abc import Callable

from kg.graph.fact_index import embed_missing_facts
from kg.graph.repository import GraphRepository
from kg.ingest.resolve import Resolver
from kg.llm.base import LLMProvider
from kg.permissions import Reader, VisibleFact, resolve_reader
from kg.query.answer import Shown, listing, pick_relevant, write_answer
from kg.query.notes import open_point_note
from kg.query.retrieve import Retrieved, retrieve
from kg.query.schemas import (
    FactOut,
    OpenPoint,
    QueryRequest,
    QueryResponse,
    SourceOut,
    Understanding,
)
from kg.query.select import select
from kg.query.understand import understand

HISTORY_TYPES = {"history", "affected"}  # these keep superseded values and ignore the day
MAX_FACTS = 60  # facts handed to the answer step
NOT_KNOWN = "Not known. The material available to you does not answer this question."


def _fact_out(ref: str, v: VisibleFact) -> dict:
    f = v.fact
    sources = [SourceOut(source_id=s.source_id, passage=s.passage, passages=list(s.passages), title=s.title, kind=s.kind, date=s.date,
                         stated_by_person=s.stated_by_person, stated_by_role=s.stated_by_role) for s in v.sources]
    return dict(fact_id=f.id, ref=ref, statement=f.statement, kind=f.kind, status=str(f.status), scope=f.scope,
                valid_from=f.valid_from, valid_from_precision=f.valid_from_precision,
                valid_from_phrase=f.valid_from_phrase, valid_to=f.valid_to, authority=f.authority, sources=sources)


def _points_text(points: list[OpenPoint], has_answer: bool) -> str:
    head = "Open points, not part of the answer:" if has_answer else "There is no valid rule on this. What the material holds:"
    return "\n".join([head, *(f"- {p.statement} [{p.ref}]: {p.note}" for p in points)])


def _context(u: Understanding, reader: Reader, day: dt.date, found: Retrieved) -> str:
    text = f"Asked by: {reader.role}" + (f", location {reader.location}" if reader.location else "")
    text += f"\nDate asked about: {day.isoformat()}\nQuestion type: {u.question_type}"
    if found.linked:
        text += ("\nFacts marked LINKED were found by following links in the knowledge graph from the facts about the thing "
                 "asked about: they are what is connected to it. Name them as linked; do not say how or why unless a fact says so.")
    if u.conditions:
        text += f"\nConditions named in the question: {', '.join(u.conditions)}"
    if found.not_found:
        text += f"\nNames in the question that the knowledge base does not know: {', '.join(found.not_found)}"
    return text


class Querier:
    def __init__(self, repo: GraphRepository, llm: LLMProvider, today: Callable[[], dt.date] = dt.date.today,
                 embed_fn=None):
        self.repo, self.llm, self.today, self._embed = repo, llm, today, embed_fn

    def ask(self, req: QueryRequest) -> QueryResponse:
        reader = resolve_reader(self.repo, req.reader.role, req.reader.location)
        if not reader.known:  # a role the company does not have sees nothing, so there is nothing to look up
            return QueryResponse(answer=NOT_KNOWN, as_of=req.as_of or self.today(), facts=[], open_points=[])
        u = understand(self.llm, req.question)
        day = req.as_of or u.named_date() or self.today()
        resolver = Resolver(self.repo, self.llm, **({"embed_fn": self._embed} if self._embed else {}))
        embed_missing_facts(self.repo, resolver.embed_fn)
        found = retrieve(self.repo, resolver, u, reader, req.question)
        chosen = select(found.facts, day, found.scope, u.question_type in HISTORY_TYPES, found.order)

        shown = [Shown(f"F{i}", v, linked=v.fact.id in found.linked) for i, v in enumerate(chosen.answer[:MAX_FACTS], 1)]
        shown += [Shown(f"F{len(shown) + i}", v, later=True, linked=v.fact.id in found.linked)
                  for i, v in enumerate(chosen.later, 1)]
        points = [OpenPoint(**_fact_out(f"F{len(shown) + i}", v), note=open_point_note(v.fact))
                  for i, v in enumerate(chosen.open_points, 1)]
        keep = pick_relevant(self.llm, req.question, [(p.ref, p.statement) for p in points])
        points = [p for p in points if p.ref in keep]  # facts near the topic are not open points of this question

        if not shown:  # no rule on this: open points, if any, are all there is
            text, cited = "", []
        elif not chosen.answer:  # only rules that start later: nothing holds on the day itself
            text, cited = listing(shown, day), [s.ref for s in shown]
        else:
            text, cited = write_answer(self.llm, req.question, _context(u, reader, day, found), shown, day)
            if text is None:  # no rule answers it: what concerns the question and is open is all there is
                if not points:
                    return QueryResponse(answer=NOT_KNOWN, as_of=day, facts=[], open_points=[])
                text, cited = "", []
        if points:
            text += ("\n\n" if text else "") + _points_text(points, bool(text))
        if not text:
            return QueryResponse(answer=NOT_KNOWN, as_of=day, facts=[], open_points=[])
        facts = [FactOut(**_fact_out(s.ref, s.item)) for s in shown if s.ref in cited]
        return QueryResponse(answer=text, as_of=day, facts=facts, open_points=points)
