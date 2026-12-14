"""Ask every test question through POST /query and write the answers to results/test_questions.md.

    uv run python scripts/run_test_questions.py [--url http://localhost:8000] [--out results/test_questions.md]
                                                 [--only Q01,Q02]

Needs the sources loaded first (scripts/load_sources.py). Exit code 1 if a question fails its checks."""

import argparse
import datetime as dt
import sys
from pathlib import Path

import httpx
from questions import check, load

PASSAGE = 170


def short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= PASSAGE else text[: PASSAGE - 1] + "…"


def block(q: dict, response: dict | None, problems: list[str], error: str | None) -> str:
    reader = q["reader"]["role"] + (f", {q['reader']['location']}" if q["reader"].get("location") else "")
    out = [f"### {q['id']} — {q['question']}", "",
           f"Reader: {reader} · as of: {q.get('as_of') or 'today'} · catalog: {', '.join(q.get('catalog', [])) or '-'}", "",
           f"**Expected:** {q['expected']}", ""]
    if error:
        return "\n".join(out + [f"**Result:** ❌ {error}", ""])
    out += ["**Answer:**", "", *(f"> {line}" if line else ">" for line in response["answer"].splitlines()), ""]
    if response["facts"]:
        out += ["**Facts:**", ""]
        for f in response["facts"]:
            since = f" since {f['valid_from']}" if f["valid_from"] else ""
            out.append(f"- {f['ref']} · {f['statement']} ({f['status']}, {f['scope']}{since})")
            out += [f"  - {s['source_id']}: “{short(s['passage'])}”" for s in f["sources"]]
        out.append("")
    if response["open_points"]:
        out += ["**Open points:**", ""]
        for p in response["open_points"]:
            out.append(f"- {p['statement']} ({p['status']}, {p['kind']}, {p['scope']}) — {p['note']}")
            out += [f"  - {s['source_id']}: “{short(s['passage'])}”" for s in p["sources"]]
        out.append("")
    verdict = "✅ pass" if not problems else "❌ " + "; ".join(problems)
    return "\n".join(out + [f"**Result:** {verdict}", ""])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--out", type=Path, default=Path("results/test_questions.md"))
    ap.add_argument("--only", default="", help="comma-separated question ids")
    args = ap.parse_args()
    wanted = {i.strip() for i in args.only.split(",") if i.strip()}
    questions = [q for q in load() if not wanted or q["id"] in wanted]

    blocks, rows, failed = [], [], 0
    with httpx.Client(base_url=args.url, timeout=None) as client:
        for q in questions:
            body = {"question": q["question"], "reader": q["reader"], **({"as_of": q["as_of"]} if q.get("as_of") else {})}
            r = client.post("/query", json=body)
            response, error = (r.json(), None) if r.status_code == 200 else (None, f"HTTP {r.status_code}: {r.text[:200]}")
            problems = check(q, response) if response else []
            failed += bool(problems or error)
            blocks.append(block(q, response, problems, error))
            rows.append(f"| {q['id']} | {q['question']} | {q['reader']['role']} | {q.get('as_of') or 'today'} | "
                        f"{'✅' if not (problems or error) else '❌'} |")
            print(f"{q['id']}: {'pass' if not (problems or error) else 'FAIL ' + (error or '; '.join(problems))}")

    head = ["# Test questions and answers", "",
            f"Asked through `POST /query` against the six loaded sources on {dt.date.today().isoformat()}. "
            "Answers are written by the model from the facts the graph returned; the checks are simple "
            "string checks on the response (see `scripts/questions.py`). "
            f"{len(questions) - failed} of {len(questions)} pass.", "",
            "| Id | Question | Reader | As of | Result |", "|---|---|---|---|---|", *rows, ""]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(head + blocks), encoding="utf-8")
    print(f"{len(questions) - failed}/{len(questions)} pass -> {args.out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
