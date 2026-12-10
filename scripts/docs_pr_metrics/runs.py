"""Run labels for the records draft_grade.py, review.py, and effort.py save: the main run, or an experiment run.

A docs PR's main run keeps its records where they have always been, `records/pr-<N>.json`. An experiment run re-runs
pipeline skills on a PR that already has a main run, under a label, and keeps its records apart, in
`records/runs/<label>/pr-<N>.json`, so nothing it saves touches the main run's record, and every refusal rule applies
within the run. A folder per label groups the experiment's records across PRs, and the scripts' `pr-*.json` globs,
including those of older copies of the scripts in other worktrees, don't pick them up as main-run records.

The label comes from `--run`, else from $DOCS_EVAL_RUN; the flag wins. `main`, or no label, is the main run. A label
is a slug: lowercase letters, digits, and single hyphens, at most 40 characters.

Each experiment record carries a `run` object: the label, when the run started on that record, Frances's note on what
the experiment tests, and what it skips on purpose, such as `step 7: no Gemini review`. The note and the skips are
given on the save that starts the record. The note never changes after; a later save may add a skip, never drop one.
The design is in design/grade-draft/design.md.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path

ENV = "DOCS_EVAL_RUN"
MAIN = "main"
LABEL_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_LABEL = 40


class RunError(ValueError):
    """A bad label, or a run object a save would change."""


def check_label(value: str) -> str:
    if len(value) > MAX_LABEL or not LABEL_RE.match(value):
        raise RunError(f"`{value}` isn't a run label: use lowercase letters, digits, and single hyphens, at most "
                       f"{MAX_LABEL} characters, such as `no-gemini`")
    return value


def resolve(flag: str | None, environ=None) -> str | None:
    """The run label from the flag, else from $DOCS_EVAL_RUN; None for the main run."""
    environ = os.environ if environ is None else environ
    value = flag if flag is not None else environ.get(ENV, "")
    value = value.strip()
    if not value or value == MAIN:
        return None
    return check_label(value)


def name(label: str | None) -> str:
    """How a run shows in a list or a commit message."""
    return label or MAIN


def records_dir(store: Path, label: str | None) -> Path:
    return store / "records" if label is None else store / "records" / "runs" / label


def record_path(store: Path, pr: int, label: str | None) -> Path:
    return records_dir(store, label) / f"pr-{pr}.json"


def label_of(record: dict) -> str | None:
    return (record.get("run") or {}).get("label")


def all_records(store: Path) -> list[tuple[str | None, Path]]:
    """Every record in the store, the main run's first, then each experiment run's by label, as (label, path)."""
    out = [(None, p) for p in sorted((store / "records").glob("pr-*.json"))]
    runs = store / "records" / "runs"
    if runs.is_dir():
        for folder in sorted(p for p in runs.iterdir() if p.is_dir() and LABEL_RE.match(p.name)):
            out += [(folder.name, p) for p in sorted(folder.glob("pr-*.json"))]
    return out


def wanted(label: str | None, only: list[str] | None) -> bool:
    """Does a record of run `label` pass a list's `--run` filter? No filter keeps every run."""
    return not only or name(label) in only


def filter_names(values: list[str] | None) -> list[str] | None:
    """A list's `--run` filter values, checked; `main` names the main run."""
    if not values:
        return None
    return [v if v == MAIN else check_label(v) for v in values]


def stamp(record: dict, label: str | None, note: str | None, skips: list[str] | None, pr: int) -> dict:
    """Put the run object on an experiment record, or check the one it has. The main run's record gets none, and
    refuses a note or skips, which only describe an experiment."""
    note = (note or "").strip()
    skips = [s.strip() for s in (skips or []) if s.strip()]
    if label is None:
        if note or skips:
            raise RunError("--run-note and --skip describe an experiment run; pass --run <label> with them")
        return record
    run = record.get("run")
    if run is None:
        if not note:
            raise RunError(f"run `{label}` has no record for #{pr} yet; start it with --run-note saying what the "
                           "experiment tests")
        record["run"] = {"label": label, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                         "note": note, "skipped": skips}
        return record
    if run.get("label") != label:
        raise RunError(f"the record is run `{run.get('label')}`'s, not `{label}`'s")
    if note and note != run.get("note"):
        raise RunError(f"run `{label}` on #{pr} started with another note, and it's kept; leave --run-note off")
    run["skipped"] = list(run.get("skipped", [])) + [s for s in skips if s not in run.get("skipped", [])]
    return record


def commit_message(pr: int, label: str | None, text: str) -> str:
    """A private-repo commit message that names the run."""
    return f"#{pr}: {text}" if label is None else f"#{pr} (run {label}): {text}"
