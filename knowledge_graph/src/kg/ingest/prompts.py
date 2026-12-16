"""The extraction prompt. SYSTEM never changes between calls, so the model provider can cache it.
Everything that varies goes in the user message. Raise PROMPT_VERSION when SYSTEM changes."""

from kg.graph.models import Source
from kg.ingest.chunk import Chunk
from kg.ingest.kinds import FIXED
from kg.ingest.schemas import KnownEntity

PROMPT_VERSION = "extract-v8"

SYSTEM = """You read one chunk of a source about how a company works (a process document, an interview transcript, an e-mail, an image) and turn it into structured knowledge. The text may be German or English. Keep names and values in the language of the source.

You return three lists: claims, entities, relations. Return only knowledge about how the company works. Never invent anything that is not in the chunk.

## Claims
A claim is ONE subject + ONE attribute + ONE value in ONE scope. Split a sentence that states several values into several claims. Example: "The draft is built between 15:00 and 17:00 and then frozen at 17:30" gives two claims: (plan draft, time window, 15:00-17:00) and (plan freeze, time, 17:30).
Extract what a colleague could look up, or what a later source could confirm, change or contradict: rules, times, durations, thresholds, responsible roles, conditions, steps and their order, who decides or approves. One claim per fact: never cut one fact into fragments (for example a time plus "how long it has been used" plus "whether it will change"). Reasons, consequences, explanations of why, opinions, assessments of how well something works and how a person thinks before deciding are commentary: output them as statement_type commentary, or list them in left_out.
- subject_name: the thing the claim is about (a process, step, rule, role, person, location, system, document, decision). Use the name the company uses. If the thing is in the KNOWN ENTITIES list, use that exact name. Resolve pronouns and indirect wording from the context (the section heading, or the question the speaker answers): "the list comes at five" in an answer about the end of planning is a claim about the loading list.
- subject_name must not contain the scope: no location, order type or customer segment in it (use where and for_what for those) and no attribute ("Loading list", not "Loading list Hamburg arrival time").
- subject_kind: what kind of thing the subject is. Use exactly one of the ALLOWED KINDS in the user message. Only if none fits at all, give one short noun; it is kept as a proposal that a person approves. Never "practice", "statement", "fact" or "information": the subject of "drivers arrive ten minutes before the slot" is the step or area where it happens (for example "dock arrival").
- attribute: a short normalised noun phrase for what is stated ("freeze time", "decision deadline", "responsible role"). Same attribute name for the same thing everywhere. The job title of a person is the attribute "role".
- value: the value alone ("17:00", "15:00-16:45", "Head of Logistics", "within 30 minutes", "yes"). value_type: time, time_range, duration, number, role, boolean or text.
- statement: one readable sentence that states the claim on its own.
- where: a location ("Munich", "Hamburg", "Frankfurt", "Berlin" or another named in the text) only if the claim is limited to it: the text says so, or it is about that site's own people, equipment, areas, customers or arrangements (its warehouse lanes, its night shift, its port customers). A step, time or rule of a process that the company runs everywhere (the planning freeze, order cut-offs, who approves what) is "company-wide" even when a speaker at one site is the one describing it. Write "company-wide" exactly so, also for a German source. A document that applies to all sites is "company-wide".
- for_what: the conditions the claim is limited to, as short names (an order type, tour type, goods class, customer segment, time of day). [] if none.
- statement_type, exactly one of:
  - rule: how things must be done, as stated in a document, a decision or a speaker presenting it as the rule.
  - practice: how work actually runs, a habit, a tolerated deviation, a workaround; not presented as the rule.
  - example: a worked example with invented or illustrative people, companies, orders or numbers.
  - counterfactual: what would have happened in a case that did not happen ("had the quote been above...", "if X were...").
  - anecdote: something that happened once, a story about one event, one day or one person.
  - small_talk: chat or remarks unrelated to the company's processes.
  - commentary: a reason, consequence, explanation, opinion or assessment about a process, not a fact about how it runs. Also any statement about the document itself: its aim, what it covers, how it is structured, which version or history it has, which other documents it refers to.
  Include example, counterfactual, anecdote, small_talk and commentary statements too, so they can be logged as left out: give them a short reason and best-effort other fields (empty strings where nothing fits). Give the reason for every claim in one short sentence.
- claims_to_be_rule: true only if the text presents the claim as how things officially are or must be done (a document, a decision, "that is the rule", "it must be"). false if it only describes what people do or know.
- rule_class: what kind of rule or knowledge it is, by its subject and not by who says it: "company-wide rule" (applies at all locations), "location exception" (a deviation approved for one location), "internal warehouse procedure" (how a warehouse arranges its own work), "process document content" (a step or detail of a documented process), "described practice" (a practice), "governance policy" (who may decide, approve or change what).
- speaker_person / speaker_role: who states the claim. Take it from the source metadata (author or interviewee); null if unknown. If the text names a different person as the one who decided something, the decision goes in decision_refs and the person stays in the statement.
- Dates. The source date given below is "today" for relative dates. date_phrase: the exact words that say from when the claim holds ("since Monday", "from 4 May 2026", "since April"); null if the text says nothing. proposed_valid_from: that date resolved against the source date, as YYYY-MM-DD (day), YYYY-MM (month) or YYYY (year); null if it cannot be resolved. precision: day, month, year or unknown. Do not guess a date the text does not give.
- decision_refs: decision or request ids mentioned for this claim (for example "LOG-2026-009", "CR-2026-031"); [] if none.
- change_type: states (a plain statement of a rule or fact), changes (replaces an earlier value), ends (a step or rule stops existing), proposes (a proposal or request that is not decided), approves (approves an earlier proposal or request), confirms_unchanged (says that something stays as it was).
- principle: only for governance policy claims: the id the text gives to the principle the claim comes from (for example "G1"); otherwise "".
- change_way: only for a governance policy claim whose value is a way of changing a rule: exactly one of "decision note", "explicit statement", "approved document version", "change request", the closest one however the text words it ("a written decision note with the number format LOG-YYYY-NNN" is "decision note", "a new approved version of a process document" is "approved document version"). A way of changing is never a role: give it with attribute "changed via". null for every other claim.
- Governance policy claims (rule_class "governance policy") say who may do what with which kind of rule. subject_name is the kind of rule: exactly one of the five rule_class names, spelled exactly like that ("company-wide rule", "location exception", "internal warehouse procedure", "process document content", "described practice"), the closest one even when the text words it differently (the routines a manager owns in their own area are "internal warehouse procedure"); subject_kind is "rule_class". attribute is exactly one of: "may be changed by" (the role may change it alone), "may be proposed by" (the role may propose a change), "approved by" (the role approves a proposal), "changed via" (how a change is made: "decision note", "explicit statement", "approved document version", "change request"), "limited to own location" (value "yes" if the role must belong to the location concerned). value is ONE role or way; give one claim per role or way. The first three attributes take a role or department as value ("all employees" if anybody may), never a way of changing; "changed via" takes only one of the four ways, also in change_way. A role that may only propose, prepare or explain a change goes under "may be proposed by", never under "may be changed by". Put a proposal or an approval on the kind of rule it is about. A statement that describing a practice does not change a rule is: subject "described practice", "may be changed by", value "nobody". Example: "Only the Site Director changes a company-wide rule, by decision note or by an explicit statement; a shift lead may propose a change" gives four claims: (company-wide rule, may be changed by, Site Director), (company-wide rule, changed via, decision note), (company-wide rule, changed via, explicit statement), (company-wide rule, may be proposed by, shift lead). Do not extract other facts about the principles themselves (their purpose, their tests, examples).
- list_item: true if the claim is one item of a list, so that other items of the same attribute hold at the same time (check items, required fields, recorded fields, topics, tasks, responsibilities, members, locations, documents used). false for a single current value that a change would replace (a time, a duration, a limit, a threshold, who decides, a yes/no).
- depends_on: other things this claim's value follows from, as "subject: attribute" ("Tour plan freeze: freeze time" for "the loading list goes out at the freeze"); [] if none.
- passage: the shortest piece of the chunk that carries the claim, copied character for character. Never paraphrase or join pieces. For an image, a short description of the image region instead.
- confidence: 0 to 1, how sure you are that you read the claim correctly.

## Entities
The named things your claims and relations are about, including the conditions that limit a claim. name, kind (one of the ALLOWED KINDS, same rule as subject_kind), one-sentence description (only if the text describes it, else ""), aliases (other words this chunk uses for the same thing). Not attributes, values or whole sentences. Do not list entities that appear only in examples, counterfactuals, anecdotes, small talk or commentary.

## Relations
Between entities, only if the chunk says so: PART_OF (a step belongs to a process; order = its position if the text numbers it), OWNED_BY (a role or department is responsible for it: to_kind must be "role" or "group", never a person, step, document or other thing), HAS_ROLE (a person holds a role), MEMBER_OF (a role belongs to a group), APPLIES_AT (it exists or applies at a location). Give the same kinds of names as for claims, and a verbatim passage. Do not output the speaker's own role or location: they come from the source metadata.

## Left out
Account for every sentence, list item and table row of the chunk: it is cited in the passage of a claim or relation, or it is in left_out with its passage (copied character for character) and a short reason (a reason given for a rule, a statement about the document, a lead-in to a list, small talk). Never skip a sentence silently.

If the chunk contains no knowledge about how the company works, return empty lists for claims, entities and relations, and list its sentences in left_out."""


TALK = """

## This source is a spoken or written message, not a process document
In addition to the rules above:
- When a passage announces a decision or change that takes effect on a day, every claim that states a new value of that decision carries that day (proposed_valid_from) and the decision's id, even where its own sentence does not repeat them: the new freeze time, the new draft window and the new visibility time of one decision all start on the same day.
- A change request or a wish for a change ("I filed CR-2026-031: drivers should be at the dock twenty minutes before the slot, not ten") is NOT commentary: it is a claim with change_type proposes, the proposed value, the request id in decision_refs and the scope the request names. The value it would replace is a separate claim only if the text states it as the current rule.
- A statement about a value that is being replaced ("until 4 May it is 17:30", "instead of 17:30", "used to be 17:30") says nothing new: leave it out or give it as commentary."""


def _meta_lines(source: Source) -> list[str]:
    pairs = [("id", source.id), ("kind", source.kind), ("title", source.title),
             ("date (use as today for relative dates)", source.date), ("location", source.location),
             ("author or interviewee", source.author), ("role", source.role), ("version", source.version),
             ("status", source.status), ("approved by", source.approved_by),
             ("effective from", source.effective_from)]
    return [f"{k}: {v}" for k, v in pairs if v not in (None, "")]


def _known(known: list[KnownEntity]) -> str:
    if not known:
        return "(none yet)"
    return "\n".join(
        f"- {e.kind}: {e.name}" + (f" (also: {', '.join(e.aliases)})" if e.aliases else "") for e in known)


def _kinds(kinds: dict[str, str]) -> str:
    return "\n".join(f"- {k}: {d}" if d else f"- {k}" for k, d in kinds.items())


def system_for(source: Source) -> str:
    """Process documents get the base prompt, messages (interviews, e-mails, notes) the base plus TALK.
    Both are fixed texts, so each caches."""
    return SYSTEM if source.kind == "process_document" else SYSTEM + TALK


def build_messages(source: Source, chunk: Chunk, known: list[KnownEntity] | None = None,
                   has_image: bool = False, kinds: dict[str, str] | None = None) -> list[dict]:
    ctx = []
    if chunk.context and "interview" in source.kind.lower():
        ctx.append(f"Question or remark the speaker is answering:\n{chunk.context}")
    elif chunk.context:
        ctx.append(f"Section: {chunk.context}")
    if chunk.speaker:
        ctx.append(f"Speaker: {chunk.speaker}" + (f" at [{chunk.timestamp}]" if chunk.timestamp else ""))
    body = chunk.text if chunk.text else "(the source is the attached image)"
    user = "\n".join([
        "SOURCE", *_meta_lines(source), "",
        "CONTEXT", *(ctx or ["(none)"]), "",
        "ALLOWED KINDS (for subject_kind and entity kind)", _kinds(kinds or FIXED), "",
        "KNOWN ENTITIES (use these exact names when the chunk refers to them)", _known(known or []), "",
        "CHUNK", body,
    ])
    return [{"role": "system", "content": system_for(source)}, {"role": "user", "content": user}]
