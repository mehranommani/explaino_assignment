"""Ingest every source in a folder through POST /ingest, oldest first, and print what each one did.

    uv run python scripts/load_sources.py <folder> [--url http://localhost:8000] [--out reports]

With --out, the full report of each source is saved there as <source id>.json. A report quotes the source text,
so keep that folder out of git. Files that carry no source metadata (a dataset README, the assignment text) are skipped. The same source
sent twice leaves the graph unchanged, so the script can be run again."""

import argparse
import functools
import json
import sys
import time
from pathlib import Path

import httpx

from kg.ingest.parse import ParseError, parse_file

print = functools.partial(print, flush=True)  # noqa: A001 - progress is read while the script runs
SUFFIXES = {".pdf", ".md", ".json", ".txt"}
RETRIES, PAUSE = 4, 60  # a rate-limited model gives a 502; what was read is cached, so a retry only continues
BUCKETS = ("added", "confirmed", "superseded", "disputed", "pending", "ended", "affected")


def sources_in(folder: Path) -> list[tuple[str, Path]]:
    """(source id, file) of every readable source, oldest first."""
    found = []
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in SUFFIXES:
            continue
        try:
            source = parse_file(path.name, path.read_bytes(), {}).source
        except ParseError as err:
            print(f"skipped {path.name}: {err}")
            continue
        found.append((source.date.isoformat() if source.date else "9999", source.id, path))
    return [(sid, path) for _, sid, path in sorted(found)]


def summary(report: dict) -> str:
    counts = ", ".join(f"{b} {len(report.get(b, []))}" for b in BUCKETS if report.get(b))
    dropped = len(report.get("dropped", []))
    warnings = f", warnings {len(report['warnings'])}" if report.get("warnings") else ""
    return f"{counts or 'nothing recorded'}; dropped {dropped}{warnings}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)

    todo = sources_in(args.folder)
    if not todo:
        print(f"no sources found in {args.folder}")
        return 1
    print("order:", " -> ".join(sid for sid, _ in todo))
    with httpx.Client(base_url=args.url, timeout=None) as client:
        for sid, path in todo:
            started = time.monotonic()
            for attempt in range(1, RETRIES + 2):
                r = client.post("/ingest", files={"file": (path.name, path.read_bytes())})
                if r.status_code != 502 or attempt > RETRIES:
                    break
                print(f"{sid}: {r.json().get('detail', 'HTTP 502')} - trying again in {PAUSE}s ({attempt}/{RETRIES})")
                time.sleep(PAUSE)
            if r.status_code != 200:
                print(f"{sid}: HTTP {r.status_code} {r.text[:300]}")
                return 1
            report = r.json()
            if args.out:
                (args.out / f"{sid}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"{sid} ({time.monotonic() - started:.0f}s): {summary(report)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
