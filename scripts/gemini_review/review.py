#!/usr/bin/env python3
"""Run one round of Gemini's antagonistic review of a docs PR's draft, on the first-draft rubric.

Gemini is an outside judge of Claude's writing. This script, not Claude, assembles what Gemini sees first, the
seed pack: the rubric, the changed `docs/` pages in full and as a diff against origin/v0, the engine PR's body
and diff, `llms.txt`, and, from round 2, the previous round's feedback and Claude's response to it. Gemini can
gather more with read-only tools that the script runs for it: read a file in the docs worktree, grep `docs/`,
list a directory, and view a PR in sensible-hq/sensible-docs or sensible-hq/sensible. The brief isn't in the
seed pack; Gemini reads it through a tool if it wants it.

Each round has two calls to Gemini on Vertex AI. In the first, Gemini investigates with the tools and writes
its case against the draft. In the second, with tools off, it grades each rubric question as JSON that must
match a response schema. A reply that doesn't match is sent back once with the validation error; a second
failure fails the round, and nothing records a pass. Gemini 3.1 Flash-Lite loops on tool calls when tools and
a response schema are in the same call, which is why the two are separate.

Outputs:
  - the record, under the `gemini` key of draft-grades/records/pr-<N>.json in the private repo, beside
    grade-draft's records: the grades, feedback, disagreements with the brief, and the tool-call log
  - the feedback file, <session-dir>/gemini-review-round-<k>.md, which Claude revises from. Each item has a
    stable id that Claude's response file must answer. It carries no grades.

The script prints only the round, pass or fail, and the feedback file's path, never a grade. It checks the grades
grade-draft saved in the same record: round 1 needs Claude's blind iteration 0, so Gemini can't color it; round k > 1
needs Claude's re-grade of the revision, iteration k - 1; and no round runs once Frances has graded, because her grade
is the last step. The shared record schema is in design/gemini-review/design.md.

Authenticates with the local gcloud login, as scripts/ask-gemini.sh does, fetching a fresh token for each call.
GEMINI_PROJECT, GEMINI_LOCATION and GEMINI_MODEL override the defaults. Stdlib only.

Usage:
  review.py <docs-pr> --engine-pr <n> --round <k> [--worktree DIR] [--session-dir DIR] [--store DIR]
            [--rubric FILE] [--no-grade-check]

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
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAX_ROUNDS = 3
MAX_TOOL_CALLS = 30
MAX_TURNS = 40  # model turns in the tool phase, a backstop beside the call cap
MAX_RESULT_BYTES = 20_000
MAX_SEED_BYTES = 60_000  # per seed-pack part, so one huge diff can't crowd out the rest
PR_REPOS = {"sensible-hq/sensible-docs", "sensible-hq/sensible"}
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


def record_path(store: Path, pr: int) -> Path:
    return store / "records" / f"pr-{pr}.json"


def load_record(store: Path, pr: int) -> dict:
    path = record_path(store, pr)
    return json.loads(path.read_text()) if path.exists() else {"pr": pr}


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


def save_round(store: Path, pr: int, entry: dict, error: bool = False) -> None:
    check_private, publish = private_store()
    check_private(store if store.is_dir() else store.parent)
    record = load_record(store, pr)
    gemini = record.setdefault("gemini", {"rounds": [], "errors": []})
    if error:
        gemini.setdefault("errors", []).append(entry)
    else:
        if any(r["round"] == entry["round"] for r in gemini.get("rounds", [])):
            raise Refused(f"round {entry['round']} is already saved for #{pr}, and saved rounds are never replaced")
        gemini["rounds"] = sorted(gemini.get("rounds", []) + [entry], key=lambda r: r["round"])
    path = record_path(store, pr)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n")
    what = "failed to validate" if error else ("passed" if entry["passed"] else "failed")
    publish(store, f"#{pr}: Gemini review round {entry['round']} {what}")


# --- the docs worktree -------------------------------------------------------------------------------------

def find_worktree(pr: int) -> Path:
    out = run(["gh", "pr", "view", str(pr), "--repo", "sensible-hq/sensible-docs", "--json", "headRefName"])
    if out.returncode:
        raise Refused(f"gh pr view {pr} failed: {out.stderr.strip()}")
    branch = json.loads(out.stdout)["headRefName"]
    listing = run(["git", "-C", str(REPO), "worktree", "list", "--porcelain"]).stdout
    for block in listing.split("\n\n"):
        if f"branch refs/heads/{branch}" in block:
            return Path(block.splitlines()[0].removeprefix("worktree "))
    raise Refused(f"no worktree has the docs branch `{branch}`; pass --worktree")


def find_session_dir(worktree: Path, engine_pr: int) -> Path:
    for path in sorted((worktree / ".claude/sessions").glob("*/checklist.md")):
        if re.search(rf"^# Checklist: pipeline for sensible#{engine_pr}\b", path.read_text(), re.M):
            return path.parent
    raise Refused(f"no pipeline checklist for sensible#{engine_pr} in {worktree}; pass --session-dir")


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


def check_not_saved(store: Path, pr: int, k: int) -> None:
    if any(r.get("round") == k for r in load_record(store, pr).get("gemini", {}).get("rounds", [])):
        raise Refused(f"round {k} is already saved for #{pr}, and saved rounds are never replaced; run round {k + 1}")


def commit_of(worktree: Path, rev: str | None) -> str | None:
    if not rev:
        return None
    out = run(["git", "-C", str(worktree), "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"])
    return out.stdout.strip() if out.returncode == 0 else None


def is_ancestor(worktree: Path, older: str, newer: str) -> bool:
    return run(["git", "-C", str(worktree), "merge-base", "--is-ancestor", older, newer]).returncode == 0


def check_grades(store: Path, pr: int, k: int, session: Path, worktree: Path) -> None:
    """Claude's grades come before each round, and Frances's after the last. Round 1 needs Claude's blind
    iteration 0. Round k > 1 needs iteration k - 1, Claude's grade of the revision: of the commit under review, or of
    a docs commit after the one round k - 1 reviewed."""
    record = load_record(store, pr)
    if "frances" in record:
        raise Refused(f"Frances already graded #{pr}; her grade is the last step, so the review can't run after it")
    its = claude_iterations(record)
    if not any(it.get("iteration") == 0 for it in its):
        raise Refused(f"#{pr} has no Claude iteration 0; grade the draft blind with grade-draft first, so Gemini's "
                      "review can't color it")
    if k == 1:
        return
    it = next((i for i in its if i.get("iteration") == k - 1), None)
    if it is None:
        raise Refused(f"#{pr} has no Claude iteration {k - 1}; grade the revision with grade-draft's `claude` "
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


TOOLS = {"read_file": tool_read_file, "grep_docs": tool_grep_docs, "list_dir": tool_list_dir, "view_pr": tool_view_pr}

TOOL_DECLARATIONS = [{"functionDeclarations": [
    {"name": "read_file", "description": "Read a file in the docs repo worktree, with line numbers. Paths are "
     "relative to the repo root, such as `.claude/briefs/brief-portfolio.md` or `docs/api/batch-api.md`.",
     "parameters": {"type": "OBJECT", "properties": {
         "path": {"type": "STRING"}, "start_line": {"type": "INTEGER"}, "max_lines": {"type": "INTEGER"}},
         "required": ["path"]}},
    {"name": "grep_docs", "description": "Search the published docs pages under docs/ for a regular expression, "
     "case-insensitive. Returns path:line: text for each match, up to 100.",
     "parameters": {"type": "OBJECT", "properties": {
         "pattern": {"type": "STRING"}, "path": {"type": "STRING", "description": "A folder or file under docs/"}},
         "required": ["pattern"]}},
    {"name": "list_dir", "description": "List a directory in the docs repo worktree.",
     "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}}, "required": ["path"]}},
    {"name": "view_pr", "description": "View a pull request's body, comments, or diff, in sensible-hq/sensible-docs "
     "(the docs) or sensible-hq/sensible (the engine).",
     "parameters": {"type": "OBJECT", "properties": {
         "repo": {"type": "STRING", "enum": sorted(PR_REPOS)}, "number": {"type": "INTEGER"},
         "part": {"type": "STRING", "enum": ["body", "comments", "diff"]}},
         "required": ["repo", "number", "part"]}},
]}]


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

SYSTEM = """You are an adversarial reviewer of a first draft of Sensible's developer documentation. Claude wrote the \
draft; you are the outside judge. Assume the draft has problems, and find them. Your job is to make the strongest \
honest case against the draft on each rubric question before you grade it, not to be fair to its author.

- Check every claim the draft makes about the feature against the engine PR's body and diff. A parameter, default, \
behavior, or error message the engine PR doesn't support is a defect.
- Compare the draft with the docs around it: where it sits, what it links to, and whether it repeats or contradicts \
another page. Use grep_docs, list_dir, and read_file.
- The research brief for a page is at .claude/briefs/brief-<slug>.md, where the slug is the page's file name without \
its extension. It isn't in the seed pack. If you read it, say where you disagree with it: a use case that isn't \
real, a reader it misjudges, or scope it gets wrong.
- Grade each question as a calibrated probability between 0 and 1 that the answer is yes. Around 0.5 means you \
can't tell. Don't go above 0.8 on a judgment you can't check.
- If you can't judge a question, say exactly what you were missing.
- Feedback must quote the draft's own line verbatim and give a concrete fix: the replacement text, or the content \
to add and where. "Consider clarifying" isn't a fix."""


def schema(rubric: dict) -> dict:
    keys = [k for k, _ in rubric["questions"]]
    item = {"type": "OBJECT", "properties": {
        "quote": {"type": "STRING", "description": "The draft's line, verbatim"},
        "problem": {"type": "STRING"},
        "fix": {"type": "STRING", "description": "The concrete change: replacement text, or what to add and where"}},
        "required": ["quote", "problem", "fix"]}
    return {"type": "OBJECT", "properties": {
        "questions": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "key": {"type": "STRING", "enum": keys},
            "case_against": {"type": "STRING", "description": "The strongest case that the answer is no"},
            "probability": {"type": "NUMBER", "description": "Calibrated probability that the answer is yes"},
            "could_not_judge": {"type": "STRING", "description": "What you were missing, or empty"},
            "feedback": {"type": "ARRAY", "items": item}},
            "required": ["key", "case_against", "probability", "could_not_judge", "feedback"]}},
        "brief_disagreements": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "brief": {"type": "STRING", "description": "The brief's line, verbatim"},
            "why": {"type": "STRING"}}, "required": ["brief", "why"]}}},
        "required": ["questions", "brief_disagreements"]}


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
                isinstance(i, dict) and all(isinstance(i.get(f), str) and i[f].strip() for f in ("quote", "problem", "fix"))
                for i in fb):
            errors.append(f"{key}: `feedback` must be an array of objects with non-empty `quote`, `problem`, and `fix`")
            continue
        if p < rubric["threshold"] and not fb and not (q.get("could_not_judge") or "").strip():
            errors.append(f"{key}: below the pass threshold of {rubric['threshold']}, so it needs feedback with a "
                          "quote and a fix, or `could_not_judge` saying what was missing")
    return errors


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


def task_text(ctx: dict) -> str:
    k, pr = ctx["round"], ctx["docs_pr"]
    briefs = "The research brief for each changed page, if it has one: " + ", ".join(
        f"`.claude/briefs/brief-{Path(p).stem}.md` for `{p}`" for p in ctx["pages"]) + ".\n\n"
    later = ("" if k == 1 else f" This is round {k}. Claude revised the draft after round {k - 1}; its response is "
             "above. Check each change, and hold Claude to any item it disagreed with unless its evidence holds up.")
    return (f"Review the draft in docs PR sensible-hq/sensible-docs#{pr}, which documents engine PR "
            f"sensible-hq/sensible#{ctx['engine_pr']}.{later} The seed pack is below. Use the tools to check "
            "claims and gather more context; you have up to {MAX_TOOL_CALLS} tool calls. When you're done "
            "investigating, write your case against the draft, question by question, in plain text.\n\n"
            ).replace("{MAX_TOOL_CALLS}", str(MAX_TOOL_CALLS)) + briefs + seed_pack(ctx)


GRADE_TEXT = ("Now grade the draft. For each rubric question, give the case against, your probability, what you "
              "couldn't judge, and feedback. Every question below the pass threshold of {t} needs at least one "
              "feedback item that quotes the draft's line verbatim and gives a concrete fix. List each place you "
              "disagree with a brief you read; leave it empty if you read none. Answer with JSON only.")


# --- one round ---------------------------------------------------------------------------------------------

def review(ctx: dict, poster=None) -> dict:
    """Run the tool phase, then the graded phase with one retry. Returns the validated reply, the tool log, and
    the case against."""
    raw_poster = poster or post
    clock = {"model_seconds": 0.0, "model_calls": 0}

    def poster(body: dict) -> dict:
        started = time.monotonic()
        try:
            return raw_poster(body)
        finally:
            clock["model_seconds"] += time.monotonic() - started
            clock["model_calls"] += 1

    contents = [{"role": "user", "parts": [{"text": task_text(ctx)}]}]
    system = {"parts": [{"text": SYSTEM}]}
    log: list = []
    for _ in range(MAX_TURNS):
        content = reply_content(poster({"systemInstruction": system, "contents": contents, "tools": TOOL_DECLARATIONS}))
        contents.append(content)
        calls = [p["functionCall"] for p in content.get("parts", []) if "functionCall" in p]
        if not calls:
            break
        responses = []
        for call in calls:
            if len(log) >= MAX_TOOL_CALLS:
                result = f"error: the limit of {MAX_TOOL_CALLS} tool calls is reached; write your case now"
                log.append({"n": len(log) + 1, "name": call.get("name"), "args": call.get("args") or {},
                            "error": "over the call limit, not run"})
            else:
                result = run_tool(ctx["worktree"], call.get("name", ""), call.get("args") or {}, log)
            responses.append({"functionResponse": {"name": call.get("name", ""), "id": call.get("id"),
                                                   "response": {"result": result}}})
        contents.append({"role": "user", "parts": responses})
    case_against = reply_text(contents[-1]) if contents[-1].get("role") == "model" else ""
    contents.append({"role": "user", "parts": [{"text": GRADE_TEXT.format(t=ctx["rubric"]["threshold"])}]})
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
        if not errors:
            return {"data": data, "tool_calls": log, "case_against": case_against, "attempts": attempt,
                    "clock": clock}
        contents += [content, {"role": "user", "parts": [{"text": "Your reply doesn't match the schema:\n- "
                                                          + "\n- ".join(errors) + "\nAnswer again with JSON only."}]}]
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
                                 "fix": item["fix"].strip(), "quote_found": normalize(item["quote"]) in draft})
        if q["could_not_judge"].strip():
            missing.append({"id": f"round-{k}-{slug(key)}-missing", "q": key, "question": text[key],
                            "missing": q["could_not_judge"].strip()})
    read_brief = any(c["name"] == "read_file" and "briefs/" in str(c["args"].get("path", "")) and "error" not in c
                     for c in result["tool_calls"])
    briefs = [{"id": f"round-{k}-brief-{i}", "brief": b["brief"].strip(), "why": b["why"].strip()}
              for i, b in enumerate(data["brief_disagreements"], 1)]
    return {"round": k, "at": now(), "model": model_name(), "rubric": rubric["version"],
            "threshold": rubric["threshold"], "reviewed_commit": ctx["commit"], "pages": ctx["pages"],
            "engine_pr": ctx["engine_pr"], "passed": all(g["passes"] for g in grades), "grades": grades,
            "feedback": feedback, "could_not_judge": missing, "read_brief": read_brief, "brief_disagreements": briefs,
            "case_against": result["case_against"], "tool_calls": result["tool_calls"], "attempts": result["attempts"],
            "timing": result.get("timing", {})}


def render_feedback(ctx: dict, entry: dict) -> str:
    """The handoff file Claude revises from. It names failing questions but carries no grades."""
    k, result = entry["round"], "pass" if entry["passed"] else "fail"
    lines = [f"# Gemini review, round {k}", "",
             f"Docs PR: sensible-hq/sensible-docs#{ctx['docs_pr']}",
             f"Engine PR: sensible-hq/sensible#{ctx['engine_pr']}",
             f"Round: {k}", f"Result: {result}", f"Reviewed commit: {entry['reviewed_commit']}",
             f"Reviewed at: {entry['at']}", f"Model: {entry['model']}", f"Rubric: {entry['rubric']}",
             f"Tool calls: {len(entry['tool_calls'])}", ""]
    if entry["passed"]:
        lines += ["Every rubric question passed. The review stops here.", ""]
    elif k >= MAX_ROUNDS:
        lines += ["This was the last round. Don't revise from it: Frances grades the draft next, and sees these items "
                  "after she has graded.", ""]
    else:
        lines += [f"Answer every id below in `{response_path(ctx['session'], k).name}`: a `### <id>` heading, then "
                  "`Changed:` with what you changed and the commit, or `Disagree:` with why, and the evidence. "
                  f"Then commit the revision, grade it with grade-draft as iteration {k}, and run the next round.", ""]
    if entry["feedback"]:
        lines += ["## Feedback on failing questions", ""]
        for f in entry["feedback"]:
            lines += [f"### {f['id']}", "", f"Question: {f['q']}: {f['question']}", "",
                      *[f"> {line}" for line in f["quote"].splitlines()], ""]
            if not f["quote_found"]:
                lines += ["This quote isn't verbatim in the changed pages; find the line it means.", ""]
            lines += [f"Problem: {f['problem']}", "", f"Suggested fix: {f['fix']}", ""]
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
    line += f" Review so far: {len(rounds)} round(s), {duration(in_review)} in review.py"
    return line + (f", {duration(between)} between rounds." if between else ".")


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
    args = ap.parse_args(argv)
    started, started_at = time.monotonic(), now()
    try:
        worktree = (args.worktree or find_worktree(args.docs_pr)).resolve()
        session = (args.session_dir or find_session_dir(worktree, args.engine_pr)).resolve()
        store = store_dir(args.store)
        rubric = read_rubric(find_rubric(args.rubric, worktree))
        check_protocol(args.round, session, worktree)
        if not args.no_grade_check:
            check_grades(store, args.docs_pr, args.round, session, worktree)
        check_not_saved(store, args.docs_pr, args.round)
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
                                         "passed": False}, error=True)
        print(f"review.py: round {args.round} failed: {e}. No feedback file was written; rerun the round.",
              file=sys.stderr)
        return 3
    previous = next((r for r in load_record(store, args.docs_pr).get("gemini", {}).get("rounds", [])
                     if r["round"] == args.round - 1), None)
    result["timing"] = round_timing(started, started_at, result, previous)
    entry = build_round(ctx, result)
    session.mkdir(parents=True, exist_ok=True)
    out = feedback_path(session, args.round)
    out.write_text(render_feedback(ctx, entry))
    save_round(store, args.docs_pr, entry)
    verdict = "passed" if entry["passed"] else "failed"
    rounds = [r for r in load_record(store, args.docs_pr).get("gemini", {}).get("rounds", [])
              if r["round"] <= args.round]
    print(f"Round {args.round} {verdict}. Feedback: {out}")
    print(timing_line(entry, rounds))
    return 0 if entry["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
