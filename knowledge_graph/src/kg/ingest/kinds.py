"""Entity kinds: a small fixed list the code relies on, plus a list that grows only when a person
approves. The extractor may suggest a new kind. The entity is then kept as `thing`, with the suggested kind noted,
until a person approves the name or maps it to an existing kind."""

from dataclasses import dataclass

from kg.graph.repository import GraphRepository
from kg.graph.vocabulary import Kind
from kg.ingest.names import kind_slug

CORE = {
    Kind.PERSON: "a named human; needs a real name, never a job title, desk or team",
    Kind.ROLE: "a job title that people hold, e.g. Warehouse Manager",
    Kind.GROUP: "a department or audience, e.g. Process Office, all employees",
    Kind.LOCATION: "one of the company's own sites (a city); the only kind a scope can name",
    "process": "a named way of working that is made of steps",
    "step": "one step of a process",
    "decision_note": "a written decision with an id, e.g. LOG-2026-009",
    "change_request": "a proposal with an id that has no effect until approved, e.g. CR-2026-031",
    Kind.RULE_CLASS: "a kind of rule that the authority policy talks about, e.g. dock rule",
}
GENERIC = {
    Kind.CONDITION: "anything that narrows where a claim applies: an order type, tour type, goods class, priority class",
    Kind.THING: "everything else a claim can be about: a system, document, place, outside party, vehicle, named rule or limit",
}
FIXED = {**CORE, **GENERIC}


@dataclass(frozen=True)
class Proposal:
    name: str
    entities: int
    examples: list[str]
    sources: list[str]


class Kinds:
    def __init__(self, repo: GraphRepository):
        self.repo = repo
        self._decided: dict[str, dict] = {}
        self.reload()

    def reload(self) -> None:
        self._decided = {d["name"]: d for d in self.repo.kind_decisions()}

    def allowed(self) -> dict[str, str]:
        """Kind -> definition: what the extractor may use."""
        out = dict(FIXED)
        out.update({n: d["definition"] for n, d in self._decided.items() if d["target"] == n})
        return out

    def normalise(self, kind: str) -> tuple[str, str | None]:
        """(kind to store, proposed kind). An unknown kind is stored as `thing` and proposed."""
        k = kind_slug(kind)
        if k in FIXED:
            return k, None
        if k in self._decided:
            return self._decided[k]["target"], None
        return "thing", k

    def pending(self) -> list[Proposal]:
        return [Proposal(r["name"], r["entities"], r["examples"], r["sources"]) for r in self.repo.pending_kinds()]

    def approve(self, name: str, definition: str = "") -> int:
        """Make the proposed kind a real one. Returns how many entities were relabelled."""
        return self._decide(kind_slug(name), kind_slug(name), definition)

    def map_to(self, name: str, target: str) -> int:
        """Reject the proposed name: its entities get an existing kind, and so will later ones."""
        target = kind_slug(target)
        if target not in self.allowed():
            raise ValueError(f"unknown kind '{target}'")
        return self._decide(kind_slug(name), target, "")

    def _decide(self, name: str, target: str, definition: str) -> int:
        if name in FIXED:
            raise ValueError(f"'{name}' is a fixed kind")
        self.repo.decide_kind(name, target, definition)
        moved = self.repo.apply_kind(name, target)
        self.reload()
        return moved
