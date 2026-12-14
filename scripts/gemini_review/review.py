#!/usr/bin/env python3
"""Run one round of Gemini's antagonistic review of a docs PR's draft, on the first-draft rubric.

Gemini is an outside judge of Claude's writing. This script, not Claude, assembles what Gemini sees first, the
seed pack: the rubric, the changed `docs/` pages in full and as a diff against origin/v0, the engine PR's body
and diff, `llms.txt`, and, from round 2, the previous round's feedback and Claude's response to it. Gemini can
gather more with read-only tools that the script runs for it: read a file in the docs worktree, grep `docs/`,
list a directory, and view a PR in sensible-hq/sensible-docs or sensible-hq/sensible. The brief isn't in the
seed pack; Gemini is told to read it through a tool. If a changed page has a brief and Gemini stops investigating
without reading it, the script sends one nudge to read it, the sibling pages, and the engine PR's comments. A round
that ends with no tool call at all is recorded and said in the feedback file, but doesn't fail.

Each round has two calls to Gemini on Vertex AI. In the first, Gemini investigates with the tools and writes
its case against the draft. In the second, with tools off, it grades each rubric question as JSON that must
match a response schema. A reply that doesn't match is sent back once with the validation error; a second
failure fails the round, and nothing records a pass. Gemini 3.1 Flash-Lite loops on tool calls when tools and
a response schema are in the same call, which is why the two are separate.

Gemini gives problems, not prose. Each feedback item quotes a line of a changed page, states the problem, and states
what a fix must achieve, with no replacement wording, and Gemini doesn't judge house style; the pipeline's style
step comes after the review. A quote that isn't verbatim in the changed pages, or a goal that quotes new wording, is
sent back with the same retry; if the retry still has one, the item is marked in the feedback file rather than
failing the round.

Outputs:
  - the record, under the `gemini` key of draft-grades/records/pr-<N>.json in the private repo, beside
    grade-draft's records: the grades, feedback, disagreements with the brief, the tool-call log, whether Gemini read
    the brief and was nudged, the timing, and the tokens the round used, from each call's usageMetadata
  - the feedback file, <session-dir>/gemini-review-round-<k>.md, which Claude revises from. Each item has a
    stable id that Claude's response file must answer. It carries no grades.

The run comes from the docs worktree: a worktree that holds an experiment's marker, which the script uses when it's
run from one, saves to that run's record, draft-grades/records/runs/<label>/pr-<N>.json, with its own rounds and
refusals, and reads the checklist whose `Experiment run:` line names the label; any other worktree is the main run's.
Each save prints the run it saves to. `--run` overrides the marker, is refused when they disagree, and without
--worktree looks for the docs branch's `-run-<label>` worktree. See scripts/docs_pr_metrics/runs.py.

The review has a hard cap of 3 rounds: MAX_ROUNDS is a constant, and no flag or environment variable changes it.

The script prints only the round, pass or fail, the feedback file's path, and a timing line with the tokens used,
never a grade. It checks the grades
grade-draft saved in the same record: round 1 needs Claude's blind iteration 0, so Gemini can't color it; round k > 1
needs Claude's re-grade of the revision, iteration k - 1; and no round runs once Frances has graded, because her grade
is the last step. The shared record schema is in design/gemini-review/design.md.

Authenticates with the local gcloud login, as scripts/ask-gemini.sh does, fetching a fresh token for each call.
GEMINI_PROJECT, GEMINI_LOCATION and GEMINI_MODEL override the defaults. Stdlib only.

Usage:
  review.py <docs-pr> --engine-pr <n> --round <k> [--worktree DIR] [--session-dir DIR] [--store DIR]
            [--rubric FILE] [--no-grade-check] [--run LABEL]

The record store is --store, else $GEMINI_REVIEW_STORE, else draft-grades/ next to $DOCS_EFFORT_DIR. Exits 0 when
the round passes, 1 when it fails, 2 on bad input or a refused round, 3 when Gemini's reply never validates or
the call fails.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
from string import Template
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/docs_pr_metrics"))
import runs  # noqa: E402
MAX_ROUNDS = 3  # a hard cap: no flag or environment variable raises it
MAX_TOOL_CALLS = 30
MAX_TURNS = 40  # model turns in the tool phase, a backstop beside the call cap
MAX_RESULT_BYTES = 20_000
MAX_SEED_BYTES = 60_000  # per seed-pack part, so one huge diff can't crowd out the rest
PR_REPOS = {"sensible-hq/sensible-docs", "sensible-hq/sensible"}
PROMPTS = Path(__file__).resolve().parent / "prompts"
BASE_REF = os.environ.get("GEMINI_REVIEW_BASE", "origin/v0")
RUBRIC_NAME = "evals/rubric_eval_1st_draft.md"


class Refused(Exception):
    """Bad input, or a round the protocol doesn't allow yet. Exit 2."""


class ReviewFailed(Exception):
    """Gemini's reply never validated, or the call failed. Exit 3."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def clip(text: str, limit: int) -> str:
    data = text.encode()
    if len(data) <= limit:
        return text
    return data[:limit].decode(errors="ignore") + f"\n[truncated: {len(data) - limit} more bytes]"


# --- rubric ------------------------------------------------------------------------------------------------

def read_rubric(path: Path) -> dict:
    """The rubric's text, version, pass threshold, and questions, read as draft_grade.py reads them."""
    text = path.read_text()
    version = re.search(r"^Version:\s*(\S+)", text, re.M)
    threshold = re.search(r"^Pass threshold:\s*([0-9.]+)", text, re.M)
    questions = re.findall(r"^\d+\.\s+\*\*(.+?)\*\*:\s*(.+)$", text, re.M)
    if not version or not threshold or not questions:
        raise Refused(f"{path} needs a Version line, a Pass threshold line, and numbered questions")
    return {"text": text, "version": version.group(1), "threshold": float(threshold.group(1)),
            "questions": questions}


def find_rubric(explicit: Path | None, worktree: Path) -> Path:
    for path in ([explicit] if explicit else [REPO / RUBRIC_NAME, worktree / RUBRIC_NAME]):
        if path and path.is_file():
            return path
    raise Refused(f"no rubric at {RUBRIC_NAME}; it comes with grade-draft in sensible-docs#882, or pass --rubric")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


# --- the record store --------------------------------------------------------------------------------------

def store_dir(explicit: Path | None) -> Path:
    if explicit:
        return explicit
    if os.environ.get("GEMINI_REVIEW_STORE"):
        return Path(os.environ["GEMINI_REVIEW_STORE"])
    effort = os.environ.get("DOCS_EFFORT_DIR")
    return Path(effort).parent / "draft-grades" if effort else Path.home() / ".claude" / "draft-grades"


def record_path(store: Path, pr: int, run: runs.Run | str | None = None) -> Path:
    return runs.record_path(store, pr, runs.as_run(run).label)


def load_record(store: Path, pr: int, run: runs.Run | str | None = None) -> dict:
    path = record_path(store, pr, run)
    return json.loads(path.read_text()) if path.exists() else {"pr": pr}


def ref(pr: int, run: runs.Run | str | None) -> str:
    """The PR as messages name it, with the run when it's an experiment's."""
    label = runs.as_run(run).label
    return f"#{pr}" if label is None else f"#{pr} in run `{label}`"


def claude_iterations(record: dict) -> list[dict]:
    """Claude's grades of the draft, as grade-draft's draft_grade.py saves them: `claude.iterations`, numbered from 0.
    A record from before iterations holds one grade under `claude`, with no commit; it reads as iteration 0."""
    claude = record.get("claude")
    if not claude:
        return []
    if "iterations" in claude:
        return claude["iterations"]
    return [{"iteration": 0, "at": claude.get("at"), "commit": None,
             "rubric": claude.get("rubric", record.get("rubric")), "grades": claude.get("grades", [])}]


def private_store():
    """effort.py's check that the store is in a private clone, and its commit and push."""
    sys.path.insert(0, str(REPO / "scripts/docs_pr_metrics"))
    from effort import check_private, publish  # noqa: E402
    return check_private, publish


def save_round(store: Path, pr: int, entry: dict, error: bool = False, run: runs.Run | str | None = None) -> None:
    run = runs.as_run(run)
    check_private, publish = private_store()
    check_private(store if store.is_dir() else store.parent)
    print(runs.saving_line(run, pr))
    try:
        record = runs.stamp(load_record(store, pr, run), run, pr)
    except runs.RunError as e:
        raise Refused(str(e))
    gemini = record.setdefault("gemini", {"rounds": [], "errors": []})
    if error:
        gemini.setdefault("errors", []).append(entry)
    else:
        if any(r["round"] == entry["round"] for r in gemini.get("rounds", [])):
            raise Refused(f"round {entry['round']} is already saved for {ref(pr, run)}, and saved rounds are never "
                          "replaced")
        gemini["rounds"] = sorted(gemini.get("rounds", []) + [entry], key=lambda r: r["round"])
    path = record_path(store, pr, run)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n")
    what = "failed to validate" if error else ("passed" if entry["passed"] else "failed")
    publish(store, runs.commit_message(pr, run.label, f"Gemini review round {entry['round']} {what}"))


def prompt(name: str, **values) -> str:
    """A prompt from prompts/, with its $placeholders filled. A placeholder left unfilled is an error."""
    return Template((PROMPTS / name).read_text().rstrip("\n")).substitute(values)


# --- the docs worktree -------------------------------------------------------------------------------------

def find_worktree(pr: int, label: str | None = None) -> Path:
    """The worktree of the docs PR's branch, or, in an experiment run, of its `<branch>-run-<label>` branch."""
    out = run(["gh", "pr", "view", str(pr), "--repo", "sensible-hq/sensible-docs", "--json", "headRefName"])
    if out.returncode:
        raise Refused(f"gh pr view {pr} failed: {out.stderr.strip()}")
    branch = json.loads(out.stdout)["headRefName"] + ("" if label is None else f"-run-{label}")
    listing = run(["git", "-C", str(REPO), "worktree", "list", "--porcelain"]).stdout
    for block in listing.split("\n\n"):
        if f"branch refs/heads/{branch}" in block:
            return Path(block.splitlines()[0].removeprefix("worktree "))
    raise Refused(f"no worktree has the docs branch `{branch}`; pass --worktree")


def marked_worktree(place: Path) -> Path | None:
    """The worktree that holds `place`, when it holds an experiment's marker: the run's own docs worktree."""
    root = runs.worktree_root(place)
    return root if root is not None and (root / runs.MARKER).exists() else None


def experiment_of(text: str) -> str | None:
    """A checklist's `Experiment run:` label, or None for the main run's checklist."""
    m = re.search(r"^Experiment run:[ \t]*`?([a-z0-9-]*)`?[ \t]*$", text, re.M)
    return m.group(1) if m and m.group(1) not in ("", "none", runs.MAIN) else None


def find_session_dir(worktree: Path, engine_pr: int, label: str | None = None) -> Path:
    """The folder of the run's pipeline checklist: the one whose `Experiment run:` line names the label, or, in the
    main run, one with no experiment label. A worktree off v0 can hold another run's checklist, merged with its PR."""
    for path in sorted((worktree / ".claude/sessions").glob("*/checklist.md")):
        text = path.read_text()
        if re.search(rf"^# Checklist: pipeline for sensible#{engine_pr}\b", text, re.M) and experiment_of(text) == label:
            return path.parent
    which = "the main run's" if label is None else f"run `{label}`'s"
    raise Refused(f"no pipeline checklist for sensible#{engine_pr} in {worktree} is {which}; pass --session-dir")


def git(worktree: Path, *args: str) -> str:
    out = run(["git", "-C", str(worktree), *args])
    if out.returncode:
        raise Refused(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout


def changed_pages(worktree: Path) -> list[str]:
    names = git(worktree, "diff", "--name-only", f"{BASE_REF}...HEAD", "--", "docs/").splitlines()
    return [n for n in names if (worktree / n).is_file()]


# --- feedback and response files ---------------------------------------------------------------------------

ID_RE = re.compile(r"^### (round-\d+-[a-z0-9-]+)\s*$", re.M)


def feedback_path(session: Path, k: int) -> Path:
    return session / f"gemini-review-round-{k}.md"


def response_path(session: Path, k: int) -> Path:
    return session / f"gemini-review-round-{k}-response.md"


def header(text: str, name: str) -> str | None:
    m = re.search(rf"^{re.escape(name)}:\s*(.+)$", text, re.M)
    return m.group(1).strip() if m else None


def unanswered(feedback: str, response: str) -> list[str]:
    """The feedback ids the response doesn't answer. An answer is a `### <id>` section that says `Changed:` with a
    commit hash, or `Disagree:` with a reason."""
    sections = {m.group(1): m for m in ID_RE.finditer(response)}
    missing = []
    for fid in ID_RE.findall(feedback):
        m = sections.get(fid)
        if not m:
            missing.append(fid)
            continue
        nxt = re.compile(r"^#{1,3} ", re.M).search(response, m.end())
        body = response[m.end(): nxt.start() if nxt else len(response)]
        if not (re.search(r"^Changed:.*\b[0-9a-f]{7,40}\b", body, re.M) or re.search(r"^Disagree:\s*\S", body, re.M)):
            missing.append(fid)
    return missing


def check_protocol(k: int, session: Path, worktree: Path) -> None:
    """Round k may run only after round k-1 failed, Claude answered every item, and committed a docs revision."""
    if not 1 <= k <= MAX_ROUNDS:
        raise Refused(f"round {k} isn't between 1 and {MAX_ROUNDS}; after {MAX_ROUNDS} rounds the review ends, and "
                      "Frances grades the final draft")
    if git(worktree, "status", "--porcelain", "--", "docs/").strip():
        raise Refused("the worktree has uncommitted changes under docs/; commit the revision first")
    if k == 1:
        return
    prev = feedback_path(session, k - 1)
    if not prev.is_file():
        raise Refused(f"round {k - 1} has no feedback file at {prev}")
    text = prev.read_text()
    if header(text, "Result") == "pass":
        raise Refused(f"round {k - 1} passed; there's nothing to revise")
    resp = response_path(session, k - 1)
    if not resp.is_file():
        raise Refused(f"answer round {k - 1}'s feedback in {resp} first")
    missing = unanswered(text, resp.read_text())
    if missing:
        raise Refused(f"{resp.name} doesn't answer: " + ", ".join(missing))
    reviewed = header(text, "Reviewed commit") or ""
    if not git(worktree, "log", "--format=%h", f"{reviewed}..HEAD", "--", "docs/").strip():
        raise Refused(f"no docs commit since round {k - 1} reviewed {reviewed}; commit the revision first")


def check_not_saved(store: Path, pr: int, k: int, run: runs.Run | str | None = None) -> None:
    if any(r.get("round") == k for r in load_record(store, pr, run).get("gemini", {}).get("rounds", [])):
        raise Refused(f"round {k} is already saved for {ref(pr, run)}, and saved rounds are never replaced; run "
                      f"round {k + 1}")


def commit_of(worktree: Path, rev: str | None) -> str | None:
    if not rev:
        return None
    out = run(["git", "-C", str(worktree), "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"])
    return out.stdout.strip() if out.returncode == 0 else None


def is_ancestor(worktree: Path, older: str, newer: str) -> bool:
    return run(["git", "-C", str(worktree), "merge-base", "--is-ancestor", older, newer]).returncode == 0


def check_grades(store: Path, pr: int, k: int, session: Path, worktree: Path,
                 run: runs.Run | str | None = None) -> None:
    """Claude's grades come before each round, and Frances's after the last. Round 1 needs Claude's blind
    iteration 0. Round k > 1 needs iteration k - 1, Claude's grade of the revision: of the commit under review, or of
    a docs commit after the one round k - 1 reviewed."""
    record = load_record(store, pr, run)
    if "frances" in record:
        raise Refused(f"Frances already graded {ref(pr, run)}; her grade is the last step, so the review can't run after it")
    its = claude_iterations(record)
    if not any(it.get("iteration") == 0 for it in its):
        raise Refused(f"{ref(pr, run)} has no Claude iteration 0; grade the draft blind with grade-draft first, so Gemini's "
                      "review can't color it")
    if k == 1:
        return
    it = next((i for i in its if i.get("iteration") == k - 1), None)
    if it is None:
        raise Refused(f"{ref(pr, run)} has no Claude iteration {k - 1}; grade the revision with grade-draft's `claude` "
                      f"invocation, --iteration {k - 1}, before round {k}")
    graded = commit_of(worktree, it.get("commit"))
    if graded is None:
        raise Refused(f"iteration {k - 1}'s commit `{it.get('commit')}` isn't in the docs worktree")
    head = commit_of(worktree, "HEAD")
    prev = commit_of(worktree, header(feedback_path(session, k - 1).read_text(), "Reviewed commit"))
    if graded == head or (prev and graded != prev and is_ancestor(worktree, prev, graded)
                          and is_ancestor(worktree, graded, head)):
        return
    raise Refused(f"iteration {k - 1} graded `{it.get('commit')}`, which is neither the commit under review nor a "
                  f"commit after the one round {k - 1} reviewed; grade the revision again")


# --- the tools Gemini can call -----------------------------------------------------------------------------

def refuse_path(root: Path, rel: str) -> str | None:
    """Why a path is off limits, or None. The path must stay inside the worktree, even through symlinks, and
    mustn't be git internals, an environment file, or a settings file."""
    root = root.resolve()
    target = (root / rel).resolve()
    try:
        resolved = target.relative_to(root)
    except ValueError:
        return "outside the docs worktree"
    for parts in (Path(rel).parts, resolved.parts):
        for part in parts:
            if part == ".git":
                return "git internals are off limits"
        name = parts[-1] if parts else ""
        if name.startswith(".env"):
            return "environment files are off limits"
        if fnmatch.fnmatch(name, "settings*.json"):
            return "settings files are off limits"
    return None


def tool_read_file(root: Path, args: dict) -> str:
    path = str(args.get("path", ""))
    why = refuse_path(root, path)
    if why:
        raise ValueError(f"refused `{path}`: {why}")
    target = (root / path).resolve()
    if not target.is_file():
        raise ValueError(f"no file `{path}`")
    lines = target.read_text(errors="replace").splitlines()
    start = max(int(args.get("start_line") or 1), 1)
    count = int(args.get("max_lines") or 400)
    shown = lines[start - 1: start - 1 + count]
    more = f"\n[lines {start}-{start + len(shown) - 1} of {len(lines)}]" if len(shown) < len(lines) else ""
    return "\n".join(f"{start + i}: {line}" for i, line in enumerate(shown)) + more


def tool_grep_docs(root: Path, args: dict) -> str:
    pattern, sub = str(args.get("pattern", "")), str(args.get("path") or "docs")
    if not (sub == "docs" or sub.startswith("docs/")):
        raise ValueError("grep searches under docs/ only")
    why = refuse_path(root, sub)
    if why:
        raise ValueError(f"refused `{sub}`: {why}")
    try:
        regex = re.compile(pattern, re.I)
    except re.error:
        regex = re.compile(re.escape(pattern), re.I)
    base, rootr = (root / sub).resolve(), root.resolve()
    hits = []
    files = [base] if base.is_file() else sorted(base.rglob("*"))
    for f in files:
        if not f.is_file() or f.suffix not in (".md", ".mdx", ".yaml", ".json") or refuse_path(root, str(f.relative_to(rootr))):
            continue
        for n, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            if regex.search(line):
                hits.append(f"{f.relative_to(rootr)}:{n}: {line.strip()[:300]}")
                if len(hits) >= 100:
                    return "\n".join(hits) + "\n[stopped at 100 matches]"
    return "\n".join(hits) or "no matches"


def tool_list_dir(root: Path, args: dict) -> str:
    path = str(args.get("path") or ".")
    why = refuse_path(root, path) if path not in (".", "") else None
    if why:
        raise ValueError(f"refused `{path}`: {why}")
    target = (root / path).resolve()
    if not target.is_dir():
        raise ValueError(f"no directory `{path}`")
    entries = [e.name + ("/" if e.is_dir() else "") for e in sorted(target.iterdir()) if e.name != ".git"]
    return "\n".join(entries) or "empty"


def tool_view_pr(_root: Path, args: dict) -> str:
    repo, part = str(args.get("repo", "")), str(args.get("part", "body"))
    if repo not in PR_REPOS:
        raise ValueError(f"PRs can be viewed in {' and '.join(sorted(PR_REPOS))} only")
    try:
        number = int(args.get("number"))
    except (TypeError, ValueError):
        raise ValueError("number must be a PR number")
    if part == "diff":
        out = run(["gh", "pr", "diff", str(number), "--repo", repo])
        if out.returncode:
            raise ValueError(f"gh pr diff failed: {out.stderr.strip()[:300]}")
        return out.stdout
    if part not in ("body", "comments"):
        raise ValueError("part is body, comments, or diff")
    fields = "title,body,state,url" if part == "body" else "comments,reviews"
    out = run(["gh", "pr", "view", str(number), "--repo", repo, "--json", fields])
    if out.returncode:
        raise ValueError(f"gh pr view failed: {out.stderr.strip()[:300]}")
    data = json.loads(out.stdout)
    if part == "body":
        return f"{data.get('title')}\n{data.get('url')} ({data.get('state')})\n\n{data.get('body') or ''}"
    notes = [f"{c.get('author', {}).get('login')}: {c.get('body')}" for c in data.get("comments", [])]
    notes += [f"{r.get('author', {}).get('login')} ({r.get('state')}): {r.get('body')}" for r in data.get("reviews", [])
              if r.get("body")]
    return "\n\n".join(notes) or "no comments"


# usageMetadata's token counts, and the names the round's `usage` sums them under.
USAGE_FIELDS = {"promptTokenCount": "prompt_tokens", "candidatesTokenCount": "response_tokens",
                "thoughtsTokenCount": "thoughts_tokens", "totalTokenCount": "total_tokens"}

TOOLS = {"read_file": tool_read_file, "grep_docs": tool_grep_docs, "list_dir": tool_list_dir, "view_pr": tool_view_pr}

TOOL_DECLARATIONS = json.loads((PROMPTS / "tools.json").read_text())


def run_tool(root: Path, name: str, args: dict, log: list) -> str:
    entry = {"n": len(log) + 1, "name": name, "args": args}
    try:
        if name not in TOOLS:
            raise ValueError(f"no tool named {name}")
        started = time.monotonic()
        try:
            result = TOOLS[name](root, args)
        finally:
            entry["seconds"] = round(time.monotonic() - started, 2)
        entry["bytes"] = len(result.encode())
    except (ValueError, OSError, subprocess.TimeoutExpired) as e:
        result = f"error: {e}"
        entry["error"] = str(e)
    entry["truncated"] = len(result.encode()) > MAX_RESULT_BYTES
    log.append(entry)
    return clip(result, MAX_RESULT_BYTES)


# --- Gemini on Vertex AI -----------------------------------------------------------------------------------

def endpoint() -> str:
    if os.environ.get("GEMINI_ENDPOINT"):
        return os.environ["GEMINI_ENDPOINT"]
    project = os.environ.get("GEMINI_PROJECT", "sensible-vertex-ci")
    location = os.environ.get("GEMINI_LOCATION", "global")
    host = "aiplatform.googleapis.com" if location == "global" else f"{location}-aiplatform.googleapis.com"
    return (f"https://{host}/v1/projects/{project}/locations/{location}/publishers/google/models/"
            f"{model_name()}:generateContent")


def model_name() -> str:
    return os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")


def access_token() -> str:
    out = run(["gcloud", "auth", "application-default", "print-access-token"])
    if out.returncode or not out.stdout.strip():
        raise ReviewFailed("no gcloud login; run: gcloud auth application-default login")
    return out.stdout.strip()


def post(body: dict) -> dict:
    """One generateContent call. The token is never printed or logged."""
    req = urllib.request.Request(endpoint(), data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {access_token()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        raise ReviewFailed(f"Gemini returned HTTP {e.code}: {e.read().decode(errors='replace')[:500]}")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        raise ReviewFailed(f"the call to Gemini failed: {e}")


def reply_content(response: dict) -> dict:
    try:
        return response["candidates"][0]["content"]
    except (KeyError, IndexError, TypeError):
        raise ReviewFailed(f"Gemini's reply has no content: {json.dumps(response.get('promptFeedback', response))[:500]}")


def reply_text(content: dict) -> str:
    return "".join(p.get("text", "") for p in content.get("parts", []) if not p.get("thought"))


# --- the prompt and the schema -----------------------------------------------------------------------------

SYSTEM = prompt("system.md")


def schema(rubric: dict) -> dict:
    """prompts/response-schema.json, with the rubric's question keys as the only allowed keys."""
    out = json.loads((PROMPTS / "response-schema.json").read_text())
    out["properties"]["questions"]["items"]["properties"]["key"]["enum"] = [k for k, _ in rubric["questions"]]
    return out


def validate(data, rubric: dict) -> list[str]:
    """Problems with a structured reply: the schema's shape, plus one entry per rubric question, probabilities in
    [0, 1], and feedback, or what was missing, for every question below the pass threshold."""
    errors = []
    if not isinstance(data, dict):
        return ["the reply isn't a JSON object"]
    qs, briefs = data.get("questions"), data.get("brief_disagreements")
    if not isinstance(qs, list):
        return ["`questions` must be an array"]
    if not isinstance(briefs, list) or not all(
            isinstance(b, dict) and all(isinstance(b.get(f), str) and b[f].strip() for f in ("brief", "why"))
            for b in briefs):
        errors.append("`brief_disagreements` must be an array of objects with non-empty `brief` and `why`")
    keys = [k for k, _ in rubric["questions"]]
    seen = [q.get("key") for q in qs if isinstance(q, dict)]
    if sorted(seen) != sorted(keys):
        errors.append(f"`questions` must have exactly one entry for each key: {', '.join(keys)}; got {seen}")
    for q in qs:
        if not isinstance(q, dict):
            errors.append("each question must be an object")
            continue
        key, p = q.get("key"), q.get("probability")
        if not isinstance(p, (int, float)) or isinstance(p, bool) or not 0 <= p <= 1:
            errors.append(f"{key}: `probability` must be a number between 0 and 1")
            continue
        for f in ("case_against", "could_not_judge"):
            if not isinstance(q.get(f), str):
                errors.append(f"{key}: `{f}` must be a string")
        if not (isinstance(q.get("case_against"), str) and q["case_against"].strip()):
            errors.append(f"{key}: `case_against` can't be empty")
        fb = q.get("feedback")
        if not isinstance(fb, list) or not all(
                isinstance(i, dict) and all(isinstance(i.get(f), str) and i[f].strip() for f in FEEDBACK_FIELDS)
                for i in fb):
            errors.append(f"{key}: `feedback` must be an array of objects with non-empty `quote`, `problem`, and "
                          "`goal`")
            continue
        if p < rubric["threshold"] and not fb and not (q.get("could_not_judge") or "").strip():
            errors.append(f"{key}: below the pass threshold of {rubric['threshold']}, so it needs feedback with a "
                          "quote, a problem, and a goal, or `could_not_judge` saying what was missing")
    return errors


FEEDBACK_FIELDS = ("quote", "problem", "goal")
# A double-quoted span of 4 or more words: in a goal, wording Gemini proposes, unless the draft already has it.
QUOTED_RE = re.compile(r'["\u201c]([^"\u201c\u201d]+)["\u201d]')


def suggests_wording(goal: str, draft: str) -> bool:
    """Does the goal quote wording the draft doesn't have, which reads as replacement text?"""
    return any(len(span.split()) >= 4 and normalize(span) not in draft for span in QUOTED_RE.findall(goal))


def soft_problems(data: dict, draft: str) -> list[str]:
    """Problems with a valid reply's feedback that are worth one retry but don't fail the round: a quote that isn't
    verbatim in the changed pages, and a goal that proposes wording. `draft` is the changed pages, normalized."""
    out = []
    for q in data.get("questions", []):
        for item in q.get("feedback", []):
            if normalize(item["quote"]) not in draft:
                out.append(f"{q['key']}: the quote `{item['quote'][:80]}` isn't verbatim in the changed pages; copy "
                           "one line exactly from a changed page")
            if suggests_wording(item["goal"], draft):
                out.append(f"{q['key']}: the goal `{item['goal'][:80]}` proposes wording; say what a fix must "
                           "achieve, not the words")
    return out


def seed_pack(ctx: dict) -> str:
    """The context the script picks for Gemini. Claude doesn't choose any of it."""
    wt, rubric = ctx["worktree"], ctx["rubric"]
    parts = [f"# Rubric (version {rubric['version']}, pass threshold {rubric['threshold']})\n\n{rubric['text']}"]
    for page in ctx["pages"]:
        parts.append(f"# Changed page: {page}\n\n" + clip((wt / page).read_text(errors="replace"), MAX_SEED_BYTES))
    diff = git(wt, "diff", f"{BASE_REF}...HEAD", "--", "docs/")
    parts.append(f"# Diff of the changed pages against {BASE_REF}\n\n```diff\n{clip(diff, MAX_SEED_BYTES)}\n```")
    eng = ctx["engine_pr"]
    parts.append(f"# Engine PR sensible-hq/sensible#{eng}\n\n"
                 + clip(tool_view_pr(wt, {"repo": "sensible-hq/sensible", "number": eng, "part": "body"}), MAX_SEED_BYTES))
    parts.append(f"# Engine PR diff\n\n```diff\n"
                 + clip(tool_view_pr(wt, {"repo": "sensible-hq/sensible", "number": eng, "part": "diff"}), MAX_SEED_BYTES)
                 + "\n```")
    llms = wt / "llms.txt"
    if llms.is_file():
        parts.append("# llms.txt, the docs' index\n\n" + clip(llms.read_text(errors="replace"), MAX_SEED_BYTES))
    k = ctx["round"]
    if k > 1:
        for path, what in ((feedback_path(ctx["session"], k - 1), "your feedback"),
                           (response_path(ctx["session"], k - 1), "Claude's response to it")):
            parts.append(f"# Round {k - 1}: {what}\n\n{path.read_text()}")
    return "\n\n".join(parts)


def brief_paths(ctx: dict) -> list[str]:
    """The research briefs of the changed pages that have one in the worktree."""
    paths = [f".claude/briefs/brief-{Path(p).stem}.md" for p in ctx["pages"]]
    return [p for p in dict.fromkeys(paths) if (ctx["worktree"] / p).is_file()]


def read_a_brief(log: list) -> bool:
    """Did a tool call read a brief? From the tool log, not Gemini's word."""
    return any(c["name"] == "read_file" and "briefs/" in str(c["args"].get("path", "")) and "error" not in c
               for c in log)


def task_text(ctx: dict) -> str:
    k, pr = ctx["round"], ctx["docs_pr"]
    found = brief_paths(ctx)
    briefs = ("The research briefs of the changed pages: " + ", ".join(f"`{b}`" for b in found) + ".\n\n" if found
              else "No changed page has a research brief.\n\n")
    later = "" if k == 1 else prompt("later-round.md", round=k, previous_round=k - 1)
    return (prompt("task.md", docs_pr=pr, engine_pr=ctx["engine_pr"], later_round=later,
                   max_tool_calls=MAX_TOOL_CALLS) + "\n\n" + briefs + seed_pack(ctx))


# --- one round ---------------------------------------------------------------------------------------------

def review(ctx: dict, poster=None) -> dict:
    """Run the tool phase, then the graded phase with one retry. Returns the validated reply, the tool log, and
    the case against."""
    raw_poster = poster or post
    clock = {"model_seconds": 0.0, "model_calls": 0}
    usage = {name: 0 for name in USAGE_FIELDS.values()}

    def poster(body: dict) -> dict:
        started = time.monotonic()
        try:
            response = raw_poster(body)
        finally:
            clock["model_seconds"] += time.monotonic() - started
            clock["model_calls"] += 1
        meta = response.get("usageMetadata") or {} if isinstance(response, dict) else {}
        for field, name in USAGE_FIELDS.items():
            usage[name] += int(meta.get(field) or 0)
        return response

    contents = [{"role": "user", "parts": [{"text": task_text(ctx)}]}]
    system = {"parts": [{"text": SYSTEM}]}
    log: list = []
    briefs, nudged, cases = brief_paths(ctx), False, []
    for _ in range(MAX_TURNS):
        content = reply_content(poster({"systemInstruction": system, "contents": contents, "tools": TOOL_DECLARATIONS}))
        contents.append(content)
        calls = [p["functionCall"] for p in content.get("parts", []) if "functionCall" in p]
        if not calls:
            cases.append(reply_text(content).strip())
            if briefs and not nudged and not read_a_brief(log) and len(log) < MAX_TOOL_CALLS:
                # Gemini wrote its case without reading the brief: one nudge to investigate first.
                nudged = True
                contents.append({"role": "user", "parts": [{"text": prompt(
                    "nudge.md", briefs=", ".join(f"`{b}`" for b in briefs))}]})
                continue
            break
        responses = []
        for call in calls:
            if len(log) >= MAX_TOOL_CALLS:
                result = prompt("call-limit.md", max_tool_calls=MAX_TOOL_CALLS)
                log.append({"n": len(log) + 1, "name": call.get("name"), "args": call.get("args") or {},
                            "error": "over the call limit, not run"})
            else:
                result = run_tool(ctx["worktree"], call.get("name", ""), call.get("args") or {}, log)
            responses.append({"functionResponse": {"name": call.get("name", ""), "id": call.get("id"),
                                                   "response": {"result": result}}})
        contents.append({"role": "user", "parts": responses})
    case_against = "\n\n".join(c for c in cases if c)
    investigation = {"tool_calls": sum(1 for c in log if "over the call limit" not in c.get("error", "")),
                     "briefs": briefs, "read_brief": read_a_brief(log), "nudged": nudged}
    investigation["no_tool_calls"] = investigation["tool_calls"] == 0
    draft = normalize("\n".join((ctx["worktree"] / p).read_text(errors="replace") for p in ctx["pages"]))
    contents.append({"role": "user", "parts": [{"text": prompt("grade.md", threshold=ctx["rubric"]["threshold"])}]})
    config = {"responseMimeType": "application/json", "responseSchema": schema(ctx["rubric"])}
    errors: list[str] = []
    for attempt in (1, 2):
        content = reply_content(poster({"systemInstruction": system, "contents": contents, "tools": TOOL_DECLARATIONS,
                                        "toolConfig": {"functionCallingConfig": {"mode": "NONE"}},
                                        "generationConfig": config}))
        text = reply_text(content)
        try:
            data = json.loads(text)
            errors = validate(data, ctx["rubric"])
        except json.JSONDecodeError as e:
            data, errors = None, [f"the reply isn't valid JSON: {e}"]
        # A quote that isn't verbatim, or a goal with wording, gets the retry too, but doesn't fail the round.
        soft = [] if errors else soft_problems(data, draft)
        if not errors and (not soft or attempt == 2):
            return {"data": data, "tool_calls": log, "case_against": case_against, "attempts": attempt,
                    "clock": clock, "usage": usage, "investigation": investigation}
        contents += [content, {"role": "user", "parts": [{"text": prompt(
            "schema-retry.md", errors="\n".join(f"- {e}" for e in errors + soft))}]}]
    raise ReviewFailed("Gemini's reply didn't match the schema after one retry: " + "; ".join(errors[:5]))


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[`*_>]", "", text).split()).lower()


def build_round(ctx: dict, result: dict) -> dict:
    """The record entry for the round, with an id on every item Claude must answer."""
    rubric, k, data = ctx["rubric"], ctx["round"], result["data"]
    text = {k2: q for k2, q in rubric["questions"]}
    draft = normalize("\n".join((ctx["worktree"] / p).read_text(errors="replace") for p in ctx["pages"]))
    by_key = {q["key"]: q for q in data["questions"]}
    grades, feedback, missing = [], [], []
    for key, _ in rubric["questions"]:
        q = by_key[key]
        passed = q["probability"] >= rubric["threshold"]
        grades.append({"q": key, "p": q["probability"], "case_against": q["case_against"].strip(),
                       "could_not_judge": q["could_not_judge"].strip(), "passes": passed})
        if not passed:
            for i, item in enumerate(q["feedback"], 1):
                feedback.append({"id": f"round-{k}-{slug(key)}-{i}", "q": key, "question": text[key],
                                 "quote": item["quote"].strip(), "problem": item["problem"].strip(),
                                 "goal": item["goal"].strip(), "quote_found": normalize(item["quote"]) in draft,
                                 "suggests_wording": suggests_wording(item["goal"], draft)})
        if q["could_not_judge"].strip():
            missing.append({"id": f"round-{k}-{slug(key)}-missing", "q": key, "question": text[key],
                            "missing": q["could_not_judge"].strip()})
    read_brief = read_a_brief(result["tool_calls"])
    investigation = result.get("investigation") or {
        "tool_calls": len(result["tool_calls"]), "briefs": [], "read_brief": read_brief, "nudged": False,
        "no_tool_calls": not result["tool_calls"]}
    briefs = [{"id": f"round-{k}-brief-{i}", "brief": b["brief"].strip(), "why": b["why"].strip()}
              for i, b in enumerate(data["brief_disagreements"], 1)]
    return {"round": k, "at": now(), "model": model_name(), "rubric": rubric["version"],
            "threshold": rubric["threshold"], "reviewed_commit": ctx["commit"], "pages": ctx["pages"],
            "engine_pr": ctx["engine_pr"], "passed": all(g["passes"] for g in grades), "grades": grades,
            "feedback": feedback, "could_not_judge": missing, "read_brief": read_brief, "brief_disagreements": briefs,
            "case_against": result["case_against"], "tool_calls": result["tool_calls"], "attempts": result["attempts"],
            "investigation": investigation, "timing": result.get("timing", {}), "usage": result.get("usage", {})}


def render_feedback(ctx: dict, entry: dict) -> str:
    """The handoff file Claude revises from. It names failing questions but carries no grades."""
    k, result = entry["round"], "pass" if entry["passed"] else "fail"
    inv = entry["investigation"]
    brief = "no changed page has one" if not inv["briefs"] else ("yes" if inv["read_brief"] else "no")
    lines = [f"# Gemini review, round {k}", "",
             f"Docs PR: sensible-hq/sensible-docs#{ctx['docs_pr']}",
             f"Engine PR: sensible-hq/sensible#{ctx['engine_pr']}",
             f"Round: {k}", f"Result: {result}", f"Reviewed commit: {entry['reviewed_commit']}",
             f"Reviewed at: {entry['at']}", f"Model: {entry['model']}", f"Rubric: {entry['rubric']}",
             f"Tool calls: {inv['tool_calls']}", f"Read the brief: {brief}",
             f"Nudged to investigate: {'yes' if inv['nudged'] else 'no'}", ""]
    if inv["no_tool_calls"]:
        lines += ["Gemini made no tool calls" + (", even after the nudge to read the brief" if inv["nudged"] else "")
                  + ". It judged from the seed pack alone, without checking the brief, the sibling pages, or the "
                  "engine PR's comments, so weigh its items with that in mind.", ""]
    if entry["passed"]:
        lines += ["Every rubric question passed. The review stops here.", ""]
    elif k >= MAX_ROUNDS:
        lines += ["This was the last round. Don't revise from it: Frances grades the draft next, and sees these items "
                  "after she has graded.", ""]
    else:
        lines += [f"Answer every id below in `{response_path(ctx['session'], k).name}`: a `### <id>` heading, then "
                  "`Changed:` with what you changed and the commit, or `Disagree:` with why, and the evidence. "
                  "Gemini states problems and what a fix must achieve; write the words yourself. "
                  f"Then commit the revision, grade it with grade-draft as iteration {k}, and run the next round.", ""]
    if entry["feedback"]:
        lines += ["## Feedback on failing questions", ""]
        for f in entry["feedback"]:
            lines += [f"### {f['id']}", "", f"Question: {f['q']}: {f['question']}", "",
                      *[f"> {line}" for line in f["quote"].splitlines()], ""]
            if not f["quote_found"]:
                lines += ["This quote isn't verbatim in the changed pages; find the line it means, and check that "
                          "it exists before you act on the item.", ""]
            lines += [f"Problem: {f['problem']}", "", f"What a fix must achieve: {f['goal']}", ""]
            if f.get("suggests_wording"):
                lines += ["This goal quotes wording. Don't use it: write the fix in house style.", ""]
    if entry["could_not_judge"]:
        lines += ["## Questions Gemini couldn't fully judge", ""]
        for m in entry["could_not_judge"]:
            lines += [f"### {m['id']}", "", f"Question: {m['q']}: {m['question']}", "", f"Missing: {m['missing']}", ""]
    if entry["brief_disagreements"]:
        lines += ["## Disagreements with the brief", ""]
        for b in entry["brief_disagreements"]:
            lines += [f"### {b['id']}", "", *[f"> {line}" for line in b["brief"].splitlines()], "", f"Why: {b['why']}", ""]
    elif not entry["read_brief"]:
        lines += ["Gemini didn't read the brief.", ""]
    lines += ["## Tool calls", ""]
    for c in entry["tool_calls"]:
        args = ", ".join(f"{a}={json.dumps(v)}" for a, v in c["args"].items())
        lines.append(f"{c['n']}. `{c['name']}({args})`" + (f": {c['error']}" if c.get("error") else ""))
    return "\n".join(lines).rstrip() + "\n"


def round_timing(started: float, started_at: str, result: dict, previous: dict | None) -> dict:
    """How long the round took and where the time went, plus the time since the previous round ended, which is
    mostly Claude revising and grading the revision."""
    total = time.monotonic() - started
    model = result.get("clock", {}).get("model_seconds", 0.0)
    tools = sum(c.get("seconds", 0.0) for c in result.get("tool_calls", []))
    timing = {"started_at": started_at, "seconds": round(total, 1), "gemini_seconds": round(model, 1),
              "gemini_calls": result.get("clock", {}).get("model_calls", 0), "tool_seconds": round(tools, 1),
              "tool_calls": len(result.get("tool_calls", [])),
              "other_seconds": round(max(total - model - tools, 0.0), 1)}
    if previous and previous.get("at"):
        gap = datetime.fromisoformat(started_at) - datetime.fromisoformat(previous["at"])
        timing["since_previous_round_seconds"] = round(gap.total_seconds(), 1)
    return timing


def duration(seconds: float) -> str:
    seconds = int(round(seconds))
    return f"{seconds // 60}m{seconds % 60:02d}s" if seconds >= 60 else f"{seconds}s"


def timing_line(entry: dict, rounds: list[dict]) -> str:
    t = entry.get("timing", {})
    line = (f"Round {entry['round']} took {duration(t.get('seconds', 0))}: Gemini {duration(t.get('gemini_seconds', 0))}"
            f" over {t.get('gemini_calls', 0)} calls, tools {duration(t.get('tool_seconds', 0))} over"
            f" {t.get('tool_calls', 0)} calls, setup and saving {duration(t.get('other_seconds', 0))}.")
    in_review = sum(r.get("timing", {}).get("seconds", 0) for r in rounds)
    between = sum(r.get("timing", {}).get("since_previous_round_seconds", 0) for r in rounds)
    u = entry.get("usage") or {}
    if u.get("total_tokens"):
        line += (f" Tokens: {u.get('prompt_tokens', 0):,} prompt, {u.get('response_tokens', 0):,} response,"
                 f" {u.get('thoughts_tokens', 0):,} thoughts, {u.get('total_tokens', 0):,} total.")
    line += f" Review so far: {len(rounds)} round(s), {duration(in_review)} in review.py"
    line += f", {duration(between)} between rounds" if between else ""
    total = sum((r.get("usage") or {}).get("total_tokens", 0) for r in rounds)
    return line + (f", {total:,} tokens." if total else ".")


def main(argv: list[str] | None = None, poster=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("docs_pr", type=int)
    ap.add_argument("--engine-pr", type=int, required=True)
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--worktree", type=Path)
    ap.add_argument("--session-dir", type=Path)
    ap.add_argument("--store", type=Path)
    ap.add_argument("--rubric", type=Path)
    ap.add_argument("--no-grade-check", "--no-blind-check", dest="no_grade_check", action="store_true",
                    help="skip the checks of Claude's and Frances's grades, such as on a PR outside the pipeline")
    ap.add_argument("--run", help="override the run the docs worktree's marker sets: a label, or `main`; refused "
                                  "when it disagrees with the marker")
    args = ap.parse_args(argv)
    started, started_at = time.monotonic(), now()
    try:
        try:
            wanted = runs.flag_label(args.run)
            worktree = (args.worktree or marked_worktree(Path.cwd()) or find_worktree(args.docs_pr, wanted)).resolve()
            this_run = runs.resolve(args.run, worktree, args.docs_pr)
            # a record of another run is refused before Gemini is called
            runs.stamp(load_record(store_dir(args.store), args.docs_pr, this_run), this_run, args.docs_pr)
        except runs.RunError as e:
            raise Refused(str(e))
        session = (args.session_dir or find_session_dir(worktree, args.engine_pr, this_run.label)).resolve()
        store = store_dir(args.store)
        rubric = read_rubric(find_rubric(args.rubric, worktree))
        check_protocol(args.round, session, worktree)
        if not args.no_grade_check:
            check_grades(store, args.docs_pr, args.round, session, worktree, this_run)
        check_not_saved(store, args.docs_pr, args.round, this_run)
        pages = changed_pages(worktree)
        if not pages:
            raise Refused(f"no changed pages under docs/ against {BASE_REF}")
        ctx = {"docs_pr": args.docs_pr, "engine_pr": args.engine_pr, "round": args.round, "worktree": worktree,
               "session": session, "rubric": rubric, "pages": pages,
               "commit": git(worktree, "rev-parse", "--short=12", "HEAD").strip()}
    except Refused as e:
        print(f"review.py: {e}", file=sys.stderr)
        return 2
    try:
        result = review(ctx, poster)
    except (ReviewFailed, ValueError) as e:
        save_round(store, args.docs_pr, {"round": args.round, "at": now(), "model": model_name(), "error": str(e),
                                         "passed": False}, error=True, run=this_run)
        print(f"review.py: round {args.round} failed: {e}. No feedback file was written; rerun the round.",
              file=sys.stderr)
        return 3
    previous = next((r for r in load_record(store, args.docs_pr, this_run).get("gemini", {}).get("rounds", [])
                     if r["round"] == args.round - 1), None)
    result["timing"] = round_timing(started, started_at, result, previous)
    entry = build_round(ctx, result)
    session.mkdir(parents=True, exist_ok=True)
    out = feedback_path(session, args.round)
    out.write_text(render_feedback(ctx, entry))
    try:
        save_round(store, args.docs_pr, entry, run=this_run)
    except Refused as e:
        print(f"review.py: {e}", file=sys.stderr)
        return 2
    verdict = "passed" if entry["passed"] else "failed"
    rounds = [r for r in load_record(store, args.docs_pr, this_run).get("gemini", {}).get("rounds", [])
              if r["round"] <= args.round]
    print(f"Round {args.round} {verdict}. Feedback: {out}")
    print(timing_line(entry, rounds))
    return 0 if entry["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
