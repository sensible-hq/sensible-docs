"""Run labels for the records draft_grade.py, review.py, and effort.py save: the main run, or an experiment run.

A docs PR's main run keeps its records where they have always been, `records/pr-<N>.json`. An experiment run re-runs
pipeline skills on a PR that already has a main run, under a label, and keeps its records apart, in
`records/runs/<label>/pr-<N>.json`, so nothing it saves touches the main run's record, and every refusal rule applies
within the run. A folder per label groups the experiment's records across PRs, and the scripts' `pr-*.json` globs,
including those of older copies of the scripts in other worktrees, don't pick them up as main-run records.

The run travels with the worktree. The experiment-run skill commits a marker, `.claude/experiment-run.json`, on the
experiment's own branch, which never merges:

    {"label": "no-style-pass", "docs_pr": 885, "branch": "<docs-branch>-run-no-style-pass",
     "note": "does the full style pass help the first draft?", "skipped": ["step 8 full style pass: the control"]}

A script that saves finds the git worktree it acts on, and reads the marker there: a marker means that experiment
run, and no marker means the main run. `--run <label>` overrides it, for list and compare from anywhere and for
tests; `--run` and a marker that disagree are refused. A marker on a branch other than its own, or in a save for
another PR, is refused too, so a marker that leaked by a merge can't send records to a run.

Each experiment record carries a `run` object: the label, when the run started on that record, and the marker's note
and skips. The note never changes after; a later save may add a skip, never drop one. The design is in
design/grade-draft/design.md.
"""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

MAIN = "main"
MARKER = Path(".claude/experiment-run.json")
LABEL_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_LABEL = 40


class RunError(ValueError):
    """A bad label or marker, a run the flag and the marker disagree on, or a run object a save would change."""


@dataclass
class Run:
    """The run a save goes to. `label` is None for the main run; `source` says where the run came from."""
    label: str | None = None
    note: str = ""
    skipped: list[str] = field(default_factory=list)
    source: str = ""
    root: Path | None = None  # the worktree the run came from


def check_label(value: str) -> str:
    if len(value) > MAX_LABEL or not LABEL_RE.match(value):
        raise RunError(f"`{value}` isn't a run label: use lowercase letters, digits, and single hyphens, at most "
                       f"{MAX_LABEL} characters, such as `no-gemini`")
    return value


def flag_label(value: str | None) -> str | None:
    """A `--run` value as a label; `main`, or blank, is the main run, None."""
    value = (value or "").strip()
    return None if value in ("", MAIN) else check_label(value)


def as_run(run: Run | str | None) -> Run:
    """A Run from a Run, a bare label, or None for the main run."""
    return run if isinstance(run, Run) else Run(label=run)


def git(path: Path, *args: str) -> str | None:
    out = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else None


def worktree_root(path: Path) -> Path | None:
    """The root of the git worktree that holds a path, or None outside git."""
    path = Path(path)
    top = git(path if path.is_dir() else path.parent, "rev-parse", "--show-toplevel")
    return Path(top) if top else None


def read_marker(root: Path) -> dict | None:
    """The experiment marker at a worktree's root, checked, or None for the main run."""
    path = Path(root) / MARKER
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text())
    except ValueError as e:
        raise RunError(f"{path} isn't JSON ({e})") from None
    if not isinstance(data, dict):
        raise RunError(f"{path} isn't a JSON object")
    check_label(str(data.get("label", "")))
    if not isinstance(data.get("docs_pr"), int) or not str(data.get("note", "")).strip() or not data.get("branch"):
        raise RunError(f"{path} needs `label`, `docs_pr`, `branch`, and `note`; the experiment-run skill writes them")
    skipped = data.get("skipped", [])
    if not isinstance(skipped, list) or not all(isinstance(s, str) for s in skipped):
        raise RunError(f"{path}: `skipped` is a list of `<what>: <reason>` strings")
    branch = git(path.parent, "rev-parse", "--abbrev-ref", "HEAD")
    if branch not in (None, "HEAD") and branch != data["branch"]:  # HEAD: detached, so no branch to check
        raise RunError(f"{path} marks run `{data['label']}` on branch `{data['branch']}`, but this worktree is on "
                       f"`{branch}`. A marker never leaves its experiment branch; remove it from `{branch}`")
    return data


def resolve(flag: str | None, place: Path | None, pr: int | None = None) -> Run:
    """The run of a save made in the worktree that holds `place`: the marker's run, or the main run without one.
    `--run` overrides it; a flag and a marker that disagree are refused, as is a marker for another PR."""
    root = worktree_root(place) if place is not None else None
    marker = read_marker(root) if root is not None else None
    if flag is not None:
        label = flag_label(flag)
        if marker is not None and label != marker["label"]:
            raise RunError(f"--run says {name_of(label)}, but {root / MARKER} says run `{marker['label']}`. Run the "
                           "command from the worktree of the run you mean, or leave off --run")
        if marker is None:
            return Run(label=label, source="--run")
    if marker is None:
        where = f"no experiment marker in {root}" if root else "not in a git worktree"
        return Run(source=where, root=root)
    if pr is not None and pr != marker["docs_pr"]:
        raise RunError(f"{root / MARKER} is run `{marker['label']}` on docs #{marker['docs_pr']}, not #{pr}; save "
                       f"#{pr} from its own worktree")
    return Run(label=marker["label"], note=str(marker["note"]).strip(),
               skipped=[s.strip() for s in marker.get("skipped", []) if s.strip()], source=str(root / MARKER),
               root=root)


def name_of(label: str | None) -> str:
    return f"run `{label}`" if label else "the main run"


def marked_elsewhere(root: Path, pr: int) -> list[tuple[str, Path]]:
    """Other worktrees of the repo whose markers are runs of this PR, as (label, worktree)."""
    out = []
    for block in (git(root, "worktree", "list", "--porcelain") or "").split("\n\n"):
        path = Path(block.splitlines()[0].removeprefix("worktree ")) if block.strip() else None
        if path is None or path == root or not (path / MARKER).is_file():
            continue
        try:
            data = json.loads((path / MARKER).read_text())
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("docs_pr") == pr and data.get("label"):
            out.append((str(data["label"]), path))
    return out


def saving_line(run: Run, pr: int | None = None) -> str:
    """The line every save prints, naming the run and where it came from. A save to the main run also names any
    other worktree that holds a run of the same PR, in case the save was meant for it."""
    line = f"Saving to {name_of(run.label)} ({run.source})." if run.source else f"Saving to {name_of(run.label)}."
    if run.label is None and run.root is not None and pr is not None:
        line += "".join(f" {path} holds run `{label}` of #{pr}; save from there to save to it."
                        for label, path in marked_elsewhere(run.root, pr))
    return line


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


def stamp(record: dict, run: Run | str | None, pr: int) -> dict:
    """Put the run object on an experiment record, or check the one it has. The main run's record gets none."""
    run = as_run(run)
    if run.label is None:
        return record
    have = record.get("run")
    if have is None:
        record["run"] = {"label": run.label, "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                         "note": run.note, "skipped": list(run.skipped)}
        return record
    if have.get("label") != run.label:
        raise RunError(f"the record is run `{have.get('label')}`'s, not `{run.label}`'s")
    if run.note and have.get("note") and run.note != have["note"]:
        raise RunError(f"run `{run.label}` on #{pr} started with the note \"{have['note']}\", and it's kept; put it "
                       f"back in {MARKER}")
    have["note"] = have.get("note") or run.note
    have["skipped"] = list(have.get("skipped", [])) + [s for s in run.skipped if s not in have.get("skipped", [])]
    return record


def commit_message(pr: int, label: str | None, text: str) -> str:
    """A private-repo commit message that names the run."""
    return f"#{pr}: {text}" if label is None else f"#{pr} (run {label}): {text}"
