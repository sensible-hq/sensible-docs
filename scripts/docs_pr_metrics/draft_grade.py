#!/usr/bin/env python3
"""Grade a docs PR's draft on the first-draft rubric: Claude at every iteration, then Frances last.

Each answer is a calibrated probability between 0 and 1 that the answer is yes. Claude grades the draft blind
right after writing it, as iteration 0, before Gemini's review. After each Gemini round that fails, Claude revises
and grades the revised draft again: iteration k follows round k. Just before Frances grades the final draft, Claude
saves its guess of her grades. She grades last, and nothing prints a grade until she has, so her grades are the
control. `list` shows every grade and the deltas once she has graded.

Questions come from evals/rubric_eval_1st_draft.md. Records live in draft-grades/records/pr-<N>.json next to
$DOCS_EFFORT_DIR (a clone of fscelliott/sensible-docs-private), and each save is committed and pushed, as effort.py
does. Every save adds to the record; no grade replaces an earlier one. The record's schema is in
design/grade-draft/design.md.

Usage:
  draft_grade.py questions                       print the five questions
  draft_grade.py claude <pr> --iteration <k> --commit <sha> <page>... < json
                                                 save Claude's grades of the docs commit as iteration k:
                                                 {"grades": [{"p", "why"} x5]}, optionally with "guess": [p x5]
  draft_grade.py guess <pr> < json               save Claude's guess of Frances's grades, {"guess": [p x5]}, with
                                                 Claude's latest iteration
  draft_grade.py frances <pr> --commit <sha> <p1..p5> [note]
                                                 save Frances's grades of the docs commit; refuses until Claude's
                                                 iterations and guess are saved, and refuses a second time
  draft_grade.py list                            for each record Frances has graded, one row per question per grade:
                                                 Claude's per iteration, Gemini's per round, the guess, each one's
                                                 delta from Frances's grade, whether hers passes the rubric's
                                                 threshold, and whether both were given under the same rubric version
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from effort import check_private, publish

RUBRIC_FILE = Path(__file__).resolve().parents[2] / "evals" / "rubric_eval_1st_draft.md"
COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$")


def read_rubric(path: Path = RUBRIC_FILE) -> tuple[str, float, list[tuple[str, str]]]:
    """The rubric's version, its pass threshold, and its numbered questions, as (key, question) pairs."""
    text = path.read_text()
    version = re.search(r"^Version:\s*(\S+)", text, re.M)
    threshold = re.search(r"^Pass threshold:\s*([0-9.]+)", text, re.M)
    questions = re.findall(r"^\d+\.\s+\*\*(.+?)\*\*:\s*(.+)$", text, re.M)
    if not version or not threshold or not questions:
        raise SystemExit(f"draft_grade.py: {path} needs a Version line, a Pass threshold line, and numbered questions")
    return version.group(1), probability(threshold.group(1)), questions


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


def commit_hash(value: str) -> str:
    if not COMMIT_RE.match(value or ""):
        raise SystemExit(f"draft_grade.py: `{value}` isn't a commit hash; pass the docs commit graded")
    return value


RUBRIC, THRESHOLD, QUESTIONS = read_rubric()


def iterations(record: dict) -> list[dict]:
    """Claude's iterations, oldest first. A record from before iterations held one grade under `claude`, with its
    guess and no commit; it reads as iteration 0."""
    claude = record.get("claude")
    if not claude:
        return []
    if "iterations" in claude:
        return claude["iterations"]
    legacy = {"iteration": 0, "at": claude.get("at"), "commit": None,
              "rubric": claude.get("rubric", record.get("rubric")), "pages": record.get("pages", []),
              "grades": claude["grades"]}
    if "guess" in claude:
        legacy["guess"] = claude["guess"]
    return [legacy]


def guessed(its: list[dict]) -> dict | None:
    """The latest iteration that carries Claude's guess of Frances's grades."""
    return next((it for it in reversed(its) if "guess" in it), None)


def refuse_after_frances(record: dict, pr: int) -> None:
    if "frances" in record:
        raise SystemExit(f"draft_grade.py: Frances already graded #{pr}, and hers is the last grade, so a grade "
                         "from Claude now isn't blind")


def save_claude(store: Path, pr: int, iteration: int, commit: str, pages: list[str], data: dict) -> dict:
    record = load(store, pr)
    refuse_after_frances(record, pr)
    its = iterations(record)
    if iteration != len(its):
        raise SystemExit(f"draft_grade.py: #{pr}'s next iteration is {len(its)}, not {iteration}; earlier "
                         "iterations are kept, never replaced")
    if iteration == 0 and record.get("gemini", {}).get("rounds"):
        raise SystemExit(f"draft_grade.py: Gemini already reviewed #{pr}, so iteration 0 wouldn't be blind")
    grades = data.get("grades", [])
    ps = five([g.get("p") for g in grades])
    whys = [str(g.get("why", "")).strip() for g in grades]
    if not all(whys):
        raise SystemExit("draft_grade.py: every grade needs a why")
    entry = {"iteration": iteration, "at": now(), "commit": commit_hash(commit), "rubric": RUBRIC, "pages": pages,
             "grades": [{"q": q, "p": p, "why": w} for (q, _), p, w in zip(QUESTIONS, ps, whys)]}
    if "guess" in data:
        entry["guess"] = five(data["guess"])
    record.update(pages=pages, claude={"iterations": its + [entry]})
    return record


def save_guess(store: Path, pr: int, data: dict) -> dict:
    record = load(store, pr)
    refuse_after_frances(record, pr)
    its = iterations(record)
    if not its:
        raise SystemExit(f"draft_grade.py: save Claude's grades of #{pr} first; the guess goes with an iteration")
    if "guess" in its[-1]:
        raise SystemExit(f"draft_grade.py: iteration {its[-1]['iteration']} of #{pr} already has a guess, and it's kept")
    its[-1]["guess"] = five(data.get("guess", []))
    its[-1]["guess_at"] = now()
    record["claude"] = {"iterations": its}
    return record


def save_frances(store: Path, pr: int, commit: str, values: list[str], note: str) -> dict:
    record = load(store, pr)
    its = iterations(record)
    if not its:
        raise SystemExit(f"draft_grade.py: save Claude's blind grades for #{pr} first, so they're the experiment")
    if not guessed(its):
        raise SystemExit(f"draft_grade.py: save Claude's guess of Frances's grades for #{pr} first")
    if "frances" in record:
        raise SystemExit(f"draft_grade.py: Frances already graded #{pr}, and her grades are kept")
    record["frances"] = {"at": now(), "rubric": RUBRIC, "commit": commit_hash(commit), "grades": five(values),
                         "note": note}
    return record


HEADER = ("pr", "question", "grader", "n", "p", "frances", "frances-minus-p", "frances-passes", "same-rubric")


def rows(store: Path) -> list[tuple]:
    """For each record Frances has graded, one row per question per grade: Claude's per iteration (grader `claude`,
    n the iteration), Gemini's per round (`gemini`, n the round), and the guess (`guess`, n the iteration it was
    saved with), each beside Frances's grade."""
    out = []
    for path in sorted((store / "records").glob("pr-*.json")):
        r = json.loads(path.read_text())
        its = iterations(r)
        if "frances" not in r or not its:
            continue  # nothing to show until she has graded
        hers_rubric = r["frances"].get("rubric", r.get("rubric"))
        guess = guessed(its)
        for i, (q, _) in enumerate(QUESTIONS):
            hers = r["frances"]["grades"][i]
            grades = [("claude", it["iteration"], it.get("rubric", r.get("rubric")), it["grades"][i]["p"]) for it in its]
            for rnd in r.get("gemini", {}).get("rounds", []):
                mine = next((g["p"] for g in rnd.get("grades", []) if g.get("q") == q), None)
                if mine is not None:
                    grades.append(("gemini", rnd["round"], rnd.get("rubric"), mine))
            if guess:
                grades.append(("guess", guess["iteration"], guess.get("rubric", r.get("rubric")), guess["guess"][i]))
            for grader, n, rubric, p in grades:
                out.append((r["pr"], q, grader, n, p, hers, round(hers - p, 2), hers >= THRESHOLD,
                            rubric == hers_rubric))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("questions")
    c = sub.add_parser("claude")
    c.add_argument("pr", type=int)
    c.add_argument("--iteration", type=int, required=True)
    c.add_argument("--commit", required=True)
    c.add_argument("pages", nargs="+")
    g = sub.add_parser("guess")
    g.add_argument("pr", type=int)
    f = sub.add_parser("frances")
    f.add_argument("pr", type=int)
    f.add_argument("--commit", required=True)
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
        print(f"pass threshold: {THRESHOLD}")
        print("\t".join(HEADER))
        for row in rows(store):
            print("\t".join(str(v) for v in row))
        return 0

    # the folder may not exist yet; check the clone it will live in
    check_private(store if store.is_dir() else store.parent)
    if args.cmd == "claude":
        record = save_claude(store, args.pr, args.iteration, args.commit, args.pages, json.load(sys.stdin))
        save(store, record)
        publish(store, f"#{args.pr}: Claude graded iteration {args.iteration} of the draft")
        print(f"Saved Claude's iteration {args.iteration} for #{args.pr}. It stays hidden until Frances grades.")
    elif args.cmd == "guess":
        record = save_guess(store, args.pr, json.load(sys.stdin))
        save(store, record)
        publish(store, f"#{args.pr}: Claude guessed Frances's grades")
        print(f"Saved Claude's guess for #{args.pr}. It stays hidden until Frances grades.")
    else:
        record = save_frances(store, args.pr, args.commit, args.grades, " ".join(args.note))
        save(store, record)
        publish(store, f"#{args.pr}: Frances graded the draft")
        print(f"Saved Frances's grades for #{args.pr}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
