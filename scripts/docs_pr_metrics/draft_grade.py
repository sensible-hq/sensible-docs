#!/usr/bin/env python3
"""Grade a docs PR's first draft on five goal-centered questions, Claude first and blind, then Frances.

Each answer is a calibrated probability between 0 and 1 that the answer is yes. Claude saves its own
grades and its guess of Frances's grades before she sees the questions, and nothing prints them until
she has answered, so her grades are the control and Claude's are the experiment. `list` shows the
deltas once both are saved.

Records live in draft-grades/records/pr-<N>.json next to $DOCS_EFFORT_DIR (a clone of
fscelliott/sensible-docs-private), and each save is committed and pushed, as effort.py does.

Usage:
  draft_grade.py questions                      print the five questions
  draft_grade.py claude <pr> <page>... < json    save Claude's grades and guess: {"grades": [{"p", "why"} x5], "guess": [p x5]}
  draft_grade.py frances <pr> <p1..p5> [note]    save Frances's grades; refuses until Claude's are saved
  draft_grade.py list                           one row per question per record with both grades
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from effort import check_private, publish

RUBRIC = "draft-grade-v1"

QUESTIONS = [
    ("information architecture", "Is it placed and organized where a reader with this goal would look, and does it fit the goals they already bring to Sensible?"),
    ("example", "Does its example or scenario show a real reader's situation and why the feature matters? If it has none, does it need none?"),
    ("purpose", "Does it convey, clearly and as simply as possible, the purpose of the feature or the problem it solves, in the context of the product's overall feature set?"),
    ("gaps", "Can a reader get from their goal to a result with no missing step and no missing concept?"),
    ("size", "Is it right-sized: as long as the reader's goal needs, and no longer?"),
]


def store_dir() -> Path:
    effort = os.environ.get("DOCS_EFFORT_DIR")
    return Path(effort).parent / "draft-grades" if effort else Path.home() / ".claude" / "draft-grades"


def record_path(store: Path, pr: int) -> Path:
    return store / "records" / f"pr-{pr}.json"


def load(store: Path, pr: int) -> dict:
    path = record_path(store, pr)
    return json.loads(path.read_text()) if path.exists() else {"pr": pr, "rubric": RUBRIC}


def save(store: Path, record: dict) -> None:
    path = record_path(store, record["pr"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def probability(value) -> float:
    p = float(value)
    if not 0 <= p <= 1:
        raise SystemExit(f"draft_grade.py: {value} isn't between 0 and 1")
    return p


def five(values: list) -> list[float]:
    if len(values) != len(QUESTIONS):
        raise SystemExit(f"draft_grade.py: expected {len(QUESTIONS)} grades, got {len(values)}")
    return [probability(v) for v in values]


def save_claude(store: Path, pr: int, pages: list[str], data: dict) -> dict:
    record = load(store, pr)
    if "frances" in record:
        raise SystemExit(f"draft_grade.py: Frances already graded #{pr}, so a grade from Claude now isn't blind")
    grades = data.get("grades", [])
    ps = five([g.get("p") for g in grades])
    whys = [str(g.get("why", "")).strip() for g in grades]
    if not all(whys):
        raise SystemExit("draft_grade.py: every grade needs a why")
    record.update(pages=pages, claude={
        "at": now(),
        "grades": [{"q": q, "p": p, "why": w} for (q, _), p, w in zip(QUESTIONS, ps, whys)],
        "guess": five(data.get("guess", [])),
    })
    return record


def save_frances(store: Path, pr: int, values: list[str], note: str) -> dict:
    record = load(store, pr)
    if "claude" not in record:
        raise SystemExit(f"draft_grade.py: save Claude's blind grades for #{pr} first, so they're the experiment")
    record["frances"] = {"at": now(), "grades": five(values), "note": note}
    return record


def rows(store: Path) -> list[tuple]:
    out = []
    for path in sorted((store / "records").glob("pr-*.json")):
        r = json.loads(path.read_text())
        if "frances" not in r or "claude" not in r:
            continue  # nothing to compare until both are saved
        for i, (q, _) in enumerate(QUESTIONS):
            mine, guess, hers = r["claude"]["grades"][i]["p"], r["claude"]["guess"][i], r["frances"]["grades"][i]
            out.append((r["pr"], q, mine, guess, hers, round(hers - mine, 2), round(hers - guess, 2)))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("questions")
    c = sub.add_parser("claude")
    c.add_argument("pr", type=int)
    c.add_argument("pages", nargs="+")
    f = sub.add_parser("frances")
    f.add_argument("pr", type=int)
    f.add_argument("grades", nargs=len(QUESTIONS))
    f.add_argument("note", nargs="*")
    sub.add_parser("list")
    args = ap.parse_args()

    store = store_dir()
    if args.cmd == "questions":
        for n, (q, text) in enumerate(QUESTIONS, 1):
            print(f"{n}. {q}: {text}")
        return 0
    if args.cmd == "list":
        print("pr\tquestion\tclaude\tguess\tfrances\tfrances-claude\tfrances-guess")
        for row in rows(store):
            print("\t".join(str(v) for v in row))
        return 0

    # the folder may not exist yet; check the clone it will live in
    check_private(store if store.is_dir() else store.parent)
    if args.cmd == "claude":
        record = save_claude(store, args.pr, args.pages, json.load(sys.stdin))
        save(store, record)
        publish(store, f"#{args.pr}: Claude graded the draft blind")
        print(f"Saved Claude's grades and guess for #{args.pr}. They stay hidden until Frances grades it.")
    else:
        record = save_frances(store, args.pr, args.grades, " ".join(args.note))
        save(store, record)
        publish(store, f"#{args.pr}: Frances graded the draft")
        print(f"Saved Frances's grades for #{args.pr}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
