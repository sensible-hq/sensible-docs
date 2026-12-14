#!/usr/bin/env python3
"""Grade a docs PR's draft on the first-draft rubric: Claude at every iteration, then Frances last.

Each answer is a calibrated probability between 0 and 1 that the answer is yes. Claude grades the draft blind
right after writing it, as iteration 0, before Gemini's review. After each Gemini round that fails, Claude revises
and grades the revised draft again: iteration k follows round k. After the review, the pipeline's style pass styles
the draft, and Claude grades it once more, as its last iteration, the commit Frances grades. Just before she grades,
Claude saves its guess of her grades. She grades last, and nothing prints a grade until she has, so her grades are the
control. `list` shows every grade and the deltas once she has graded.

Questions come from evals/rubric_eval_1st_draft.md. Records live in draft-grades/records/pr-<N>.json next to
$DOCS_EFFORT_DIR (a clone of fscelliott/sensible-docs-private), and each save is committed and pushed, as effort.py
does. Every save adds to the record; no grade replaces an earlier one. The record's schema is in
design/grade-draft/design.md.

An experiment run re-runs the pipeline on a PR that already has a main run. A save run in an experiment's worktree,
which holds its marker, goes to draft-grades/records/runs/<label>/pr-<N>.json, apart from the main run's, and every
refusal applies within the run; elsewhere it goes to the main run. Each save prints the run it saves to. `--run`
overrides the marker, and is refused when they disagree. See runs.py.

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
  draft_grade.py list [--run <label>]...         for each record Frances has graded, one row per question per grade:
                                                 Claude's per iteration, Gemini's per round, the guess, each one's
                                                 delta from Frances's grade, whether hers passes the rubric's
                                                 threshold, and whether both were given under the same rubric version;
                                                 the run column names the run, and --run keeps only the runs named
  draft_grade.py compare <pr> [--run <a> [--run <b>]]
                                                 one PR's grades per question per grader, side by side: the main run
                                                 against run a, or run a against run b; with no --run, the main run
                                                 against the worktree's run. A run Frances hasn't graded shows no
                                                 grade, as in list.

The saves take [--run <label>] after the subcommand, an override for tests; the worktree's marker sets the run.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import runs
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


def record_path(store: Path, pr: int, run: runs.Run | str | None = None) -> Path:
    return runs.record_path(store, pr, runs.as_run(run).label)


def load(store: Path, pr: int, run: runs.Run | str | None = None) -> dict:
    path = record_path(store, pr, run)
    return json.loads(path.read_text()) if path.exists() else {"pr": pr, "rubric": RUBRIC}


def ref(pr: int, run: runs.Run | str | None) -> str:
    """The PR as messages name it, with the run when it's an experiment's."""
    label = runs.as_run(run).label
    return f"#{pr}" if label is None else f"#{pr} in run `{label}`"


def save(store: Path, record: dict) -> None:
    path = record_path(store, record["pr"], runs.label_of(record))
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


def refuse_after_frances(record: dict, pr: int, run: runs.Run | str | None = None) -> None:
    if "frances" in record:
        raise SystemExit(f"draft_grade.py: Frances already graded {ref(pr, run)}, and hers is the last grade, so a "
                         "grade from Claude now isn't blind")


def start(store: Path, pr: int, run: runs.Run | str | None, can_start: bool = True) -> dict:
    """The run's record, with its run object put on or checked. Only Claude's iteration 0 starts a record, so a save
    that can't start one gets the empty record back, and refuses it for what it lacks."""
    run = runs.as_run(run)
    record = load(store, pr, run)
    if not can_start and run.label is not None and "run" not in record:
        return record
    try:
        return runs.stamp(record, run, pr)
    except runs.RunError as e:
        raise SystemExit(f"draft_grade.py: {e}")


def save_claude(store: Path, pr: int, iteration: int, commit: str, pages: list[str], data: dict,
                run: runs.Run | str | None = None) -> dict:
    record = start(store, pr, run)
    refuse_after_frances(record, pr, run)
    its = iterations(record)
    if iteration != len(its):
        raise SystemExit(f"draft_grade.py: {ref(pr, run)}'s next iteration is {len(its)}, not {iteration}; earlier "
                         "iterations are kept, never replaced")
    if iteration == 0 and record.get("gemini", {}).get("rounds"):
        raise SystemExit(f"draft_grade.py: Gemini already reviewed {ref(pr, run)}, so iteration 0 wouldn't be blind")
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


def save_guess(store: Path, pr: int, data: dict, run: runs.Run | str | None = None) -> dict:
    record = start(store, pr, run, can_start=False)
    refuse_after_frances(record, pr, run)
    its = iterations(record)
    if not its:
        raise SystemExit(f"draft_grade.py: save Claude's grades of {ref(pr, run)} first; the guess goes with an "
                         "iteration")
    if "guess" in its[-1]:
        raise SystemExit(f"draft_grade.py: iteration {its[-1]['iteration']} of {ref(pr, run)} already has a guess, "
                         "and it's kept")
    its[-1]["guess"] = five(data.get("guess", []))
    its[-1]["guess_at"] = now()
    record["claude"] = {"iterations": its}
    return record


def save_frances(store: Path, pr: int, commit: str, values: list[str], note: str,
                 run: runs.Run | str | None = None) -> dict:
    record = start(store, pr, run, can_start=False)
    its = iterations(record)
    if not its:
        raise SystemExit(f"draft_grade.py: save Claude's blind grades for {ref(pr, run)} first, so they're the "
                         "experiment")
    if not guessed(its):
        raise SystemExit(f"draft_grade.py: save Claude's guess of Frances's grades for {ref(pr, run)} first")
    if "frances" in record:
        raise SystemExit(f"draft_grade.py: Frances already graded {ref(pr, run)}, and her grades are kept")
    record["frances"] = {"at": now(), "rubric": RUBRIC, "commit": commit_hash(commit), "grades": five(values),
                         "note": note}
    return record


HEADER = ("pr", "run", "question", "grader", "n", "p", "frances", "frances-minus-p", "frances-passes", "same-rubric")


def grades_of(record: dict) -> list[tuple[str, str, int | None, str | None, float]]:
    """Every grade in a record, as (question, grader, n, rubric, p): Claude's per iteration (n the iteration),
    Gemini's per round (n the round), the guess (n the iteration it was saved with), and Frances's (n None)."""
    its = iterations(record)
    guess = guessed(its)
    out = []
    for i, (q, _) in enumerate(QUESTIONS):
        if "frances" in record:
            out.append((q, "frances", None, record["frances"].get("rubric", record.get("rubric")),
                        record["frances"]["grades"][i]))
        out += [(q, "claude", it["iteration"], it.get("rubric", record.get("rubric")), it["grades"][i]["p"])
                for it in its]
        for rnd in record.get("gemini", {}).get("rounds", []):
            mine = next((g["p"] for g in rnd.get("grades", []) if g.get("q") == q), None)
            if mine is not None:
                out.append((q, "gemini", rnd["round"], rnd.get("rubric"), mine))
        if guess:
            out.append((q, "guess", guess["iteration"], guess.get("rubric", record.get("rubric")), guess["guess"][i]))
    return out


def rows(store: Path, only: list[str] | None = None) -> list[tuple]:
    """For each record Frances has graded, in every run or the runs named, one row per question per grade: Claude's
    per iteration (grader `claude`, n the iteration), Gemini's per round (`gemini`, n the round), and the guess
    (`guess`, n the iteration it was saved with), each beside Frances's grade."""
    out = []
    for label, path in runs.all_records(store):
        if not runs.wanted(label, only):
            continue
        r = json.loads(path.read_text())
        if "frances" not in r or not iterations(r):
            continue  # nothing to show until she has graded
        hers_rubric = r["frances"].get("rubric", r.get("rubric"))
        for q, grader, n, rubric, p in grades_of(r):
            if grader == "frances":
                continue
            hers = r["frances"]["grades"][[k for k, _ in QUESTIONS].index(q)]
            out.append((r["pr"], runs.name(label), q, grader, n, p, hers, round(hers - p, 2), hers >= THRESHOLD,
                        rubric == hers_rubric))
    return out


GRADER_ORDER = ("frances", "claude-final", "claude", "gemini", "guess")


def compared(record: dict) -> list[tuple[str, str, int | None, float]]:
    """A record's grades as compare shows them: each grade from grades_of, with the guess under no n, because a
    record has one guess, and Claude's latest iteration again as `claude-final`, the draft Frances graded, so runs
    with different numbers of revisions line up."""
    out = []
    last = iterations(record)[-1]["iteration"] if iterations(record) else None
    for q, grader, n, _, p in grades_of(record):
        out.append((q, grader, None if grader == "guess" else n, p))
        if grader == "claude" and n == last:
            out.append((q, "claude-final", None, p))
    return out


def compare(store: Path, pr: int, labels: list[str | None]) -> str:
    """One PR's grades in two runs, side by side, per question per grader. A run Frances hasn't graded shows
    `hidden` for every grade, as list shows nothing of it, and a run with no record shows `no record`."""
    records = []
    for label in labels:
        path = record_path(store, pr, label)
        records.append(json.loads(path.read_text()) if path.exists() else None)
    lines = [f"#{pr}: " + " against ".join(f"run {runs.name(l)}" for l in labels), "",
             "\t".join(("run", "started", "note", "skipped", "frances-graded"))]
    for label, r in zip(labels, records):
        run = (r or {}).get("run") or {}
        graded = "no record" if r is None else ("yes" if "frances" in r else "no, so its grades stay hidden")
        lines.append("\t".join((runs.name(label), run.get("started", "–"), run.get("note", "–"),
                                "; ".join(run.get("skipped", [])) or "–", graded)))
    lines += ["", f"pass threshold: {THRESHOLD}", "\t".join(("question", "grader", "n", *map(runs.name, labels)))]
    cells: dict[tuple, dict[int, float]] = {}
    for col, r in enumerate(records):
        if r is None or "frances" not in r:
            continue
        for q, grader, n, p in compared(r):
            cells.setdefault((q, grader, n), {})[col] = p
    keys = set(cells)
    for col, r in enumerate(records):
        if r is not None and "frances" not in r:
            keys |= {(q, "frances", None) for q, _ in QUESTIONS}  # a row per question, so the hiding shows
    order = [q for q, _ in QUESTIONS]
    for q, grader, n in sorted(keys, key=lambda k: (order.index(k[0]), GRADER_ORDER.index(k[1]), k[2] or 0)):
        values = []
        for col, r in enumerate(records):
            if r is None:
                values.append("no record")
            elif "frances" not in r:
                values.append("hidden")
            else:
                p = cells.get((q, grader, n), {}).get(col)
                values.append("–" if p is None else f"{p:g}")
        lines.append("\t".join((q, grader, "–" if n is None else str(n), *values)))
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("questions")
    saving = argparse.ArgumentParser(add_help=False)
    saving.add_argument("--run", help="override the run the worktree's marker sets: a label, or `main`; refused "
                                      "when it disagrees with the marker")
    c = sub.add_parser("claude", parents=[saving])
    c.add_argument("pr", type=int)
    c.add_argument("--iteration", type=int, required=True)
    c.add_argument("--commit", required=True)
    c.add_argument("pages", nargs="+")
    g = sub.add_parser("guess", parents=[saving])
    g.add_argument("pr", type=int)
    f = sub.add_parser("frances", parents=[saving])
    f.add_argument("pr", type=int)
    f.add_argument("--commit", required=True)
    f.add_argument("grades", nargs=len(QUESTIONS))
    f.add_argument("note", nargs="*")
    ls = sub.add_parser("list")
    ls.add_argument("--run", action="append", help="show only this run; repeatable; `main` is the main run")
    cmp = sub.add_parser("compare")
    cmp.add_argument("pr", type=int)
    cmp.add_argument("--run", action="append",
                     help="once to compare the main run with this run, twice to compare two runs; with none, the "
                          "main run against the worktree's run")
    args = ap.parse_args()

    store = store_dir()
    try:
        if args.cmd == "questions":
            for n, (q, text) in enumerate(QUESTIONS, 1):
                print(f"{n}. {q}: {text}")
            return 0
        if args.cmd == "list":
            only = runs.filter_names(args.run)
            print(f"pass threshold: {THRESHOLD}")
            print("\t".join(HEADER))
            for row in rows(store, only):
                print("\t".join(str(v) for v in row))
            return 0
        if args.cmd == "compare":
            if len(args.run or []) > 2:
                raise SystemExit("draft_grade.py: compare takes --run once or twice")
            labels = [runs.flag_label(v) for v in args.run or []]
            if not labels:
                here = runs.resolve(None, Path.cwd()).label
                if here is None:
                    raise SystemExit("draft_grade.py: this worktree is the main run's; pass --run <label> to compare "
                                     "the main run with an experiment run")
                labels = [here]
            if len(labels) == 1:
                labels = [None] + labels
            print(compare(store, args.pr, labels), end="")
            return 0
        run = runs.resolve(args.run, Path.cwd(), args.pr)
    except runs.RunError as e:
        raise SystemExit(f"draft_grade.py: {e}")

    # the folder may not exist yet; check the clone it will live in
    check_private(store if store.is_dir() else store.parent)
    print(runs.saving_line(run, args.pr))
    if args.cmd == "claude":
        record = save_claude(store, args.pr, args.iteration, args.commit, args.pages, json.load(sys.stdin), run)
        save(store, record)
        publish(store, runs.commit_message(args.pr, run.label, f"Claude graded iteration {args.iteration} of the draft"))
        print(f"Saved Claude's iteration {args.iteration} for {ref(args.pr, run)}. It stays hidden until Frances "
              "grades.")
    elif args.cmd == "guess":
        record = save_guess(store, args.pr, json.load(sys.stdin), run)
        save(store, record)
        publish(store, runs.commit_message(args.pr, run.label, "Claude guessed Frances's grades"))
        print(f"Saved Claude's guess for {ref(args.pr, run)}. It stays hidden until Frances grades.")
    else:
        record = save_frances(store, args.pr, args.commit, args.grades, " ".join(args.note), run)
        save(store, record)
        publish(store, runs.commit_message(args.pr, run.label, "Frances graded the draft"))
        print(f"Saved Frances's grades for {ref(args.pr, run)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
