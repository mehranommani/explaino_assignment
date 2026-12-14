"""Step 1 of a query: the LLM says what the question is about. It does not answer and sees no facts."""

from kg.llm.base import LLMProvider
from kg.llm.structured import complete_model
from kg.query.schemas import Understanding

PROMPT_VERSION = "understand-v3"

SYSTEM = """You read a question an employee asks about how their company works and say what it is about, so that a program can look it up in a knowledge graph. You do not answer it. The question may be German or English. Use the words of the question; never translate, never invent names.

Return:
- question_type, exactly one of:
  - current_value: what applies now or on a date (a time, limit, rule, responsible role, whether something exists).
  - history: what applied earlier, or how something changed over time.
  - whole_process: the steps of a process from start to end.
  - affected: who or what a change or a removal touches.
  - dependencies: what depends on a step or rule, or what it depends on.
  - list: all rules or facts that belong to a condition or a place ("which rules apply to X").
- subjects: the things the question asks about, named the way a process document would name them: a process, step, rule, role, system, document. A verb in the question becomes the thing: "When is the tour plan frozen?" asks about the "tour plan freeze"; "Who approves a route change?" about "route change approval". Not locations, not order, tour or goods types, and not generic words such as "rules", "facts", "steps" or "process": "Which rules apply to port orders?" has no subject, only the condition "port orders".
- attributes: what is asked about those things ("freeze time", "cut-off", "who decides", "duration"). [] when the question is about the thing as a whole.
- conditions: the order types, tour types, goods classes, priority classes or customer groups the question limits itself to ("port container orders", "P1", "Brenner tours"). [] if none.
- locations: sites the question names. Words like "here", "our site" or "my location" are not names: leave them out.
- date: a calendar date the question names, as YYYY-MM-DD. null if it names none; relative words ("today", "last month") are not dates."""


def understand(llm: LLMProvider, question: str) -> Understanding:
    return complete_model(llm, "understand", [{"role": "system", "content": SYSTEM},
                                              {"role": "user", "content": f"Question: {question}"}], Understanding)
