#!/usr/bin/env python3
"""Measure how much Frances put into one docs PR, from the first prompt to the last post-merge edit.

Four sources, each counted with its size:
- Prompts she typed in the Claude Code sessions that worked on the PR, sorted by kind
  (correction, new request, question, go-ahead, unrelated) by code where it can tell and Jev otherwise.
- Comments she wrote on the PR. Claude posts its replies through her GitHub account, so a comment
  whose text appears in a session's tool calls is Claude's and isn't counted.
- Commits on the PR branch that Claude didn't co-author.
- Edits to the PR's doc pages on v0 within POST_MERGE_DAYS of the merge: direct commits, such as
  ReadMe editor syncs, and follow-up PRs, listed as candidates.

Records and Jev recordings live in $DOCS_EFFORT_DIR (default ~/.claude/docs-effort), outside this
repo, because they quote prompts from local transcripts and this repo is public. When that folder is in
a git clone, the script refuses to write unless the clone's GitHub repo is private, and commits and
pushes after each save. sensible-docs points it at a clone of fscelliott/sensible-docs-private.

Design: .claude/sessions/effort-report/design.md

An experiment run re-runs the pipeline on a PR that already has a main run. report, guess, and verdict run in an
experiment's worktree, which holds its marker, save to records/runs/<label>/pr-<N>.json, apart from the main run's,
with a `run` object from the marker; elsewhere they save to the main run. Each save prints the run it saves to.
`--run` overrides the marker, and is refused when they disagree. See runs.py.

Two ratings, each a t-shirt size (S, M, L, or XL): the effort the PR took working with Claude, and the
difficulty of the feature itself. Claude guesses both before Frances gives hers, so the guesses are blind.
With her sizes, Frances can also give her satisfaction with the whole experience, from 0 to 1, where 0.7 passes.
Claude doesn't guess it.

Usage:
  effort.py report <pr> [--replay]       measure, save the record, print the report
  effort.py guess <pr> <size> <why>      save Claude's guess of the PR's effort, and why
  effort.py guess-feature <pr> <size> <why> [--drivers d,d]
                                         save Claude's guess of the feature's difficulty, and why
  effort.py verdict <pr> <size> [feature-size] [note] [--drivers d,d] [--satisfaction 0-1]
                                         save Frances's effort size, and her feature difficulty and
                                         satisfaction if given; with a feature size, both of Claude's guesses
                                         must be saved first
  effort.py list [--run <label>]...      one row per saved record, with its run; --run keeps only the runs named
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[0] / "style"))
import metrics as M  # noqa: E402
import jev  # noqa: E402
import runs  # noqa: E402

MODEL = "jev-1.14.0"        # pinned, as in classify.py
YES = 0.7
POST_MERGE_DAYS = 7
CONTEXT_CHARS = 2000        # how much of Claude's previous reply Jev sees with a prompt
KINDS = ["correction", "new_request", "question", "go_ahead", "unrelated", "unsettled"]
SIZES = ["S", "M", "L", "XL"]  # t-shirt sizes: Claude guesses one, Frances gives hers
# What made a feature hard, when Frances or Claude names it; optional, any number of them.
DRIVERS = ["complex", "hard-to-understand", "broad-impact", "underspecified"]
RATINGS = ("guess", "verdict", "feature_guess", "feature_verdict", "satisfaction")  # kept across reruns; None until given
PASSING = 0.7  # Frances's satisfaction with the whole experience, 0 to 1, passes at this or above

UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
# "a", "q3 b", "1. a 2. c", "Q7 a, Q8 z keep it": answers to a question round
OPTION_PICK = re.compile(r"^(?:q?\d+[.:]?\s*)?[a-z]\b(?:[\s,;]+(?:q?\d+[.:]?\s*)?[a-z]\b)*[.!]?$", re.I)
GO_AHEAD = {"go ahead", "go", "yes", "yes please", "ok", "okay", "sounds good", "do it", "continue",
            "proceed", "next", "lgtm", "ship it", "yep", "y", "sure", "great", "thanks", "ok go ahead",
            "ok thanks", "ok continue", "yes go ahead", "go for it"}
# "ok unrelated: ...", "hey this is unrelated but ..."
UNRELATED_LEAD = re.compile(r"^(?:\W*(?:ok|okay|hey|so|also)\b)*\W*(?:this is )?unrelated\b", re.I)
# "more comments", "added another comment", "left a couple more comments": the comments are counted themselves
COMMENT_POINTER = re.compile(r"^(?:i )?(?:added|left)? ?(?:another|more|a few|a couple(?: more)?|some|new)? ?comments?$", re.I)
LEADING_PICK = re.compile(r"^(?:q?\d+[.:]?\s*)?[a-z][.,:]?(?:\s|$)", re.I)
CLAIMS_DIR = "scripts/doc-detective/testable-claims"
# A page test claims one thing; a table test claims one thing per row, so its rows count instead.
TEST_ID = re.compile(r'\{/\*\s*(?:code\s+)?test\s+\{[^}]*"testId":\s*"([^"]+)"')
ROW_ID = re.compile(r'\{/\*\s*row\s+\{[^}]*"rowId":\s*"([^"]+)"')
MARKUP_LINE = re.compile(r"^\s*\{/\*.*\*/\}\s*$")
# Files a tooling PR's size leaves out: generated output, and bookkeeping nearly every PR touches.
GENERATED_PATH = re.compile(r"(^|/)(jev-recordings|recordings|fixtures|reports|output|cache|\.deps|files)/"
                            r"|(^|/)TEST-MATRIX\.md$|\.(lock|html|pdf|png|jpe?g|gif|svg)$")
GENERATED_MARK = re.compile(r"\bgenerated (by|from)\b|do(?:n't| not) edit (it |this )?by hand", re.I)
BOOKKEEPING = re.compile(r"^(\.claude/settings\.json|\.claude-session|\.claude/sessions/.*)$")
PROSE = re.compile(r"\.(md|mdx|txt)$")
CLAUDE_REPLY = re.compile(r"^(?:Fixed|Done|Addressed|Changed|Removed|Reworded) in [0-9a-f]{7,40}\b")
CLAUDE_TEMPLATE = re.compile(r"^\*\*Doc-test evidence\*\*")

QUESTIONS = {
    "unrelated": {
        "type": "noul",
        "instructions": "Is `message` about something other than the documentation work described in `pr`?",
        "criteria": {
            "true": "The message is about a different task: another feature, tooling unrelated to these pages, "
                    "the author's environment, or a side errand.",
            "false": "The message is about writing, reviewing, testing, or publishing the docs in `pr`, including "
                     "examples, tests, and skills used to produce them.",
        },
    },
    "corrects": {
        "type": "noul",
        "instructions": "Does `message` tell the assistant that something it wrote or did is wrong, unclear, "
                        "too long, badly worded, or not what the author wants?",
        "criteria": {
            "true": "The message points out a mistake, rejects or changes something already written or done, "
                    "tells the assistant to undo, cut, reword, or fix it, or states a fact that contradicts "
                    "what the assistant wrote.",
            "false": "The message accepts the work so far, asks a question, or asks for something new without "
                     "faulting what exists.",
        },
    },
    "asks_new_work": {
        "type": "noul",
        "instructions": "Does `message` ask for work that `previous_reply` didn't already propose or do?",
        "criteria": {
            "true": "The message starts a task, widens the scope, or adds a requirement of its own.",
            "false": "The message only approves, picks from offered options, asks a question, or corrects "
                     "existing work.",
        },
    },
    "asks_question": {
        "type": "noul",
        "instructions": "Is `message` mainly a question the author wants answered rather than an instruction?",
        "criteria": {
            "true": "The author wants information: a status, an explanation, an opinion, or a link or diff "
                    "to look at.",
            "false": "The author wants something done, approves, or corrects.",
        },
    },
    "approves": {
        "type": "noul",
        "instructions": "Does `message` only approve, acknowledge, pick an option `previous_reply` offered, "
                        "or tell the assistant to continue?",
        "criteria": {
            "true": "Nothing in the message changes what the assistant would have done next.",
            "false": "The message adds a correction, a request, a question, or a condition.",
        },
    },
}


# ---------- pure logic ----------

@dataclass
class Item:
    """One thing Frances typed: a prompt in a session or a comment on the PR."""
    source: str                 # "prompt" or "comment"
    ts: str
    text: str
    words: int
    where: str                  # session ID, or the comment's file and line
    context: str = ""           # Claude's previous reply, or the diff line a comment is on
    kind: str = ""
    decided_by: str = ""
    answers: dict = field(default_factory=dict)


def words(text: str) -> int:
    return len(re.findall(r"\S+", text))


def read_jsonl(path: Path) -> list[dict]:
    out = []
    for line in path.read_text(errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue            # a session still being written can end mid-line
    return out


def _text(content) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")


def typed_prompt(rec: dict) -> str | None:
    """The text Frances typed, or None for every turn she didn't: hooks, skills, tool results, auto-continue."""
    if rec.get("type") != "user":
        return None
    origin = rec.get("origin")
    if not (isinstance(origin, dict) and origin.get("kind") == "human"):
        return None
    text = _text(rec.get("message", {}).get("content", "")).strip()
    m = re.search(r"<command-name>(/[^<]+)</command-name>", text)
    if m:
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
        text = f"{m.group(1)} {args.group(1).strip() if args else ''}".strip()
    if not text or text.startswith("[Request interrupted"):
        return None
    return text


def shell_command(rec: dict) -> str | None:
    if rec.get("type") != "user":
        return None
    m = re.search(r"<bash-input>(.*?)</bash-input>", _text(rec.get("message", {}).get("content", "")), re.S)
    return m.group(1).strip() if m else None


def assistant_text(rec: dict) -> str:
    if rec.get("type") != "assistant":
        return ""
    return _text(rec.get("message", {}).get("content", []))


def tool_strings(rec: dict) -> list[str]:
    """Every string in the assistant's tool calls: commands, file contents, API bodies."""
    out: list[str] = []

    def walk(v):
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    if rec.get("type") == "assistant":
        for c in rec.get("message", {}).get("content", []):
            if isinstance(c, dict) and c.get("type") == "tool_use":
                walk(c.get("input"))
    return out


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def pr_links(records: Iterable[dict], repo: str = M.DOCS_REPO) -> list[tuple[str, int]]:
    """(timestamp, PR number) for each change in the PR a session points at, in order."""
    out: list[tuple[str, int]] = []
    for r in records:
        if r.get("type") == "pr-link" and r.get("prRepository") == repo and r.get("timestamp"):
            if not out or out[-1][1] != r["prNumber"]:
                out.append((r["timestamp"], r["prNumber"]))
    return out


def owner(ts: str, links: list[tuple[str, int]]) -> int | None:
    """The PR a turn at `ts` worked on: the latest link at or before it, else the session's first link."""
    if not links:
        return None
    current = links[0][1]
    for when, pr in links:
        if when <= ts:
            current = pr
    return current


def session_prompts(records: list[dict], session: str, pr: int, linked: bool) -> tuple[list[Item], list[str]]:
    """Prompts and shell commands in one session that belong to `pr`.

    A session linked to PRs splits at each link; one named only in a checklist counts whole."""
    links = pr_links(records)
    items, shell = [], []
    last_reply = ""
    for r in records:
        if r.get("type") == "assistant":
            t = assistant_text(r)
            if t:
                last_reply = t
            continue
        ts = r.get("timestamp", "")
        belongs = owner(ts, links) == pr if (linked and links) else True
        text = typed_prompt(r)
        if text is not None:
            if belongs:
                items.append(Item("prompt", ts, text, words(text), session, last_reply[-CONTEXT_CHARS:]))
            continue
        cmd = shell_command(r)
        if cmd is not None and belongs:
            shell.append(cmd)
    return items, shell


def claude_posted(body: str, posted: list[str]) -> bool:
    """Whether a comment under Frances's account is one Claude wrote: a known reply form, or text it sent."""
    if CLAUDE_REPLY.match(body.strip()) or CLAUDE_TEMPLATE.match(body.strip()):
        return True
    head = norm(body)[:80]
    return bool(head) and any(head in p for p in posted)


def precheck(text: str) -> str | None:
    t = norm(text).rstrip(".!")
    if t in GO_AHEAD or OPTION_PICK.match(t) or COMMENT_POINTER.match(t):
        return "go_ahead"
    if UNRELATED_LEAD.match(t):
        return "unrelated"
    return None


def decide(a: dict[str, float]) -> str:
    if a["unrelated"] >= YES:
        return "unrelated"
    if a["corrects"] >= YES:
        return "correction"
    if a["asks_new_work"] >= YES:
        return "new_request"
    if a["asks_question"] >= YES:
        return "question"
    if a["approves"] >= YES:
        return "go_ahead"
    return "unsettled"


def state_for(item: Item, pr_title: str) -> dict:
    if item.source == "prompt":
        about = ("One message the author typed to an AI assistant while producing developer documentation. "
                 "`previous_reply` is the end of the assistant's reply just before it.")
        return {"pr": pr_title, "about": about, "previous_reply": item.context, "message": item.text}
    about = ("One review comment the author left on a pull request of developer documentation drafted by an AI "
             "assistant. `previous_reply` is the diff the comment is attached to.")
    return {"pr": pr_title, "about": about, "previous_reply": item.context, "message": item.text}


def classify(items: list[Item], pr_title: str) -> None:
    for it in items:
        pre = precheck(it.text)
        if pre:
            it.kind, it.decided_by = pre, "code"
            continue
        resp = jev.call(json.dumps(state_for(it, pr_title), ensure_ascii=False), QUESTIONS, model=MODEL)
        it.answers = {k: round(resp["answers"][k]["noul"], 3) for k in QUESTIONS}
        it.kind, it.decided_by = decide(it.answers), "jev"
        if it.kind == "unsettled" and LEADING_PICK.match(norm(it.text)) and it.answers["corrects"] < 0.5:
            it.kind, it.decided_by = "go_ahead", "jev+code"    # "a, but ...": an option pick with a condition


def tally(items: list[Item]) -> dict[str, dict[str, int]]:
    out = {k: {"count": 0, "words": 0} for k in KINDS}
    for it in items:
        out[it.kind]["count"] += 1
        out[it.kind]["words"] += it.words
    return out


def post_merge_commits(log: str, pr: int, tests_only: set[int] = frozenset()) -> tuple[list[dict], list[dict]]:
    """Split `git log` records after the merge into direct edits and follow-up PRs.

    Each record is "\\x1e<sha>\\x1f<iso date>\\x1f<subject>\\x1f<author email>\\x1f<body>\\x1f" followed by
    --numstat rows (author and body optional), oldest
    first. A direct edit to a page a follow-up PR changed first belongs to that follow-up's report, unless
    the follow-up only added test markup: Frances's edits to the prose still follow this PR."""
    direct, followups = [], []
    taken: set[str] = set()
    for rec in log.split("\x1e")[1:]:
        fields = rec.split("\x1f")
        sha, date, subject, stat = fields[0], fields[1], fields[2], fields[-1]
        lines, paths = 0, set()
        for row in stat.strip().splitlines():
            a, d, path = row.split("\t", 2)
            paths.add(path)
            if a != "-":
                lines += int(a) + int(d)
        if not lines:
            continue
        m = re.search(r"\(#(\d+)\)$", subject.strip())
        entry = {"sha": sha[:9], "date": date, "subject": subject.strip(), "lines": lines}
        if m and int(m.group(1)) != pr:
            followups.append({**entry, "pr": int(m.group(1))})
            if int(m.group(1)) not in tests_only:
                taken |= paths
        elif not m and not paths & taken:
            if len(fields) == 6 and M.is_claude_commit(fields[4], fields[3]):
                continue        # Claude committed straight to v0: not an edit of Frances's
            direct.append(entry)
    return direct, followups


def word_change(old: str, new: str) -> tuple[int, int]:
    """Words a reader sees added and removed between two versions of a page; a reworded word counts in both."""
    a, b = re.findall(r"\S+", old), re.findall(r"\S+", new)
    added = removed = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op in ("replace", "delete"):
            removed += i2 - i1
        if op in ("replace", "insert"):
            added += j2 - j1
    return added, removed


def per_1000(n: int, size: int) -> float | None:
    return round(1000 * n / size, 1) if size else None


def pr_kind(files: list[str]) -> str:
    """"docs" when the PR changes a docs page, else "tooling": skills, scripts, settings, design."""
    return "docs" if any(M.is_doc_file(f) for f in files) else "tooling"


def tooling_file(path: str, head: str = "") -> bool:
    """Whether a file counts toward a tooling PR's size: hand-made work, not generated or bookkeeping.

    `head` is the start of the file's new content, where a generated file says so."""
    if GENERATED_PATH.search(path) or BOOKKEEPING.match(path):
        return False
    return not GENERATED_MARK.search(head[:800])


def tooling_size_from(numstat: str, heads: dict[str, str]) -> dict:
    """Lines changed per `git diff --numstat`, split into prose and code, over the files that count."""
    code = prose = 0
    counted, skipped = [], []
    for row in numstat.splitlines():
        a, d, path = row.split("\t", 2)
        if a == "-" or not tooling_file(path, heads.get(path, "")):
            skipped.append(path)
            continue
        n = int(a) + int(d)
        counted.append(path)
        if PROSE.search(path):
            prose += n
        else:
            code += n
    return {"files": len(counted), "lines_changed": code + prose, "code_lines": code, "prose_lines": prose,
            "skipped_files": len(skipped), "counted": counted}


def markup_only(diff: str) -> bool:
    """Whether every line a diff adds or removes is MDX comment markup, such as a test, or blank."""
    changed = [l[1:] for l in diff.splitlines()
               if l[:1] in "+-" and not l.startswith(("+++", "---"))]
    return bool(changed) and all(not l.strip() or MARKUP_LINE.match(l) for l in changed)


def added_tests(diff: str) -> set[str]:
    """IDs of the page tests and table-test rows a diff adds, each one claim checked."""
    out = set()
    for line in diff.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            out |= set(TEST_ID.findall(line)) | {f"row:{r}" for r in ROW_ID.findall(line)}
    return out


def claim_files(paths: list[str], pr: int) -> tuple[str | None, str | None, list[str]]:
    """The PR's claims list, its scores, and its evidence records, from a listing of CLAIMS_DIR."""
    claims = scored = None
    records = []
    for p in paths:
        parts = p.split("/")
        if len(parts) < 5 or not re.match(rf"pr-{pr}-", parts[3]):
            continue
        if parts[4:] == ["claims", f"pr{pr}-claims.json"]:
            claims = p
        elif parts[4:] == ["claims", f"pr{pr}-scored.json"]:
            scored = p
        elif len(parts) == 5 and p.endswith(".json"):
            records.append(p)
    return claims, scored, sorted(records)


def coverage(claims: list | None, scored: list | None, records: int, tests: int) -> dict:
    covered = records + tests
    out = {"claims": None, "worth_testing": None, "records": records, "page_tests": tests,
           "covered": covered, "percent": None, "percent_worth_testing": None}
    if claims is not None:
        out["claims"] = len(claims)
        out["percent"] = round(100 * min(covered, len(claims)) / len(claims)) if claims else None
    if scored is not None:
        worth = sum(1 for c in scored if c.get("verdict") == "test")
        out["worth_testing"] = worth
        out["percent_worth_testing"] = round(100 * min(covered, worth) / worth) if worth else None
    return out


# ---------- adapters ----------

def _git(store: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(store), *args], capture_output=True, text=True)


def check_private(store: Path) -> None:
    """Refuse a store inside a git clone whose GitHub repo isn't private: the records quote Frances's prompts.
    A store outside any clone, such as the default under ~/.claude, is fine."""
    if not store.is_dir() or _git(store, "rev-parse", "--show-toplevel").returncode:
        return
    url = _git(store, "remote", "get-url", "origin").stdout.strip()
    vis = subprocess.run(["gh", "repo", "view", url, "--json", "visibility", "-q", ".visibility"],
                         capture_output=True, text=True).stdout.strip() if url else ""
    if vis != "PRIVATE":
        raise SystemExit(f"effort.py: {store} is in a clone of {url or 'a repo with no origin'}, which isn't private "
                         f"({vis or 'unknown'}); the records quote your prompts, so they only go in a private repo")


def publish(store: Path, message: str) -> None:
    """Commit and push the store's changes when it's a git clone, so every record has a copy off this machine."""
    if _git(store, "rev-parse", "--show-toplevel").returncode:
        return
    _git(store, "add", "-A", ".")
    if not _git(store, "diff", "--cached", "--quiet").returncode:
        return  # nothing changed
    _git(store, "commit", "-q", "-m", message)
    _git(store, "pull", "-q", "--rebase")
    push = _git(store, "push", "-q")
    print(f"Pushed to {_git(store, 'remote', 'get-url', 'origin').stdout.strip()}" if not push.returncode
          else f"Committed, but the push failed: {push.stderr.strip()}", file=sys.stderr)


def store_dir() -> Path:
    return Path(os.environ.get("DOCS_EFFORT_DIR", Path.home() / ".claude" / "docs-effort"))


def projects_dir() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECTS_DIR", Path.home() / ".claude" / "projects"))


def find_sessions(pr: int, named: set[str]) -> dict[str, tuple[Path, bool]]:
    """Session ID -> (transcript, linked). Linked sessions recorded a pr-link to `pr`."""
    out: dict[str, tuple[Path, bool]] = {}
    needle = f'"prNumber":{pr},'
    for f in projects_dir().glob("*/*.jsonl"):
        sid = f.stem
        text = f.read_text(errors="replace")
        if needle in text.replace(" ", "") and f'"{M.DOCS_REPO}"' in text:
            out[sid] = (f, True)
        elif sid in named:
            out.setdefault(sid, (f, False))
    return out


def writer_login() -> str:
    """The GitHub account whose comments count: Frances's, whoever opened the PR."""
    return os.environ.get("DOCS_EFFORT_LOGIN") or M.run(["gh", "api", "user", "--jq", ".login"]).strip()


def gh_list(path: str) -> list[dict]:
    out = M.run(["gh", "api", "--paginate", f"{path}?per_page=100", "--jq", ".[]"])
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def collect_comments(pr: int, login: str, posted: list[str]) -> tuple[list[Item], int]:
    items, skipped = [], 0
    base = f"repos/{M.DOCS_REPO}"
    inline = gh_list(f"{base}/pulls/{pr}/comments")
    general = gh_list(f"{base}/issues/{pr}/comments")
    reviews = gh_list(f"{base}/pulls/{pr}/reviews")
    for c in inline:
        if c["user"]["login"] != login or not c["body"].strip():
            continue
        if claude_posted(c["body"], posted):
            skipped += 1
            continue
        hunk = "\n".join(c.get("diff_hunk", "").splitlines()[-6:])
        items.append(Item("comment", c["created_at"], c["body"], words(c["body"]),
                          f"{c['path']}:{c.get('line') or c.get('original_line')}", hunk))
    for c in general + reviews:
        body = (c.get("body") or "").strip()
        if c["user"]["login"] != login or not body:
            continue
        if claude_posted(body, posted):
            skipped += 1
            continue
        items.append(Item("comment", c.get("created_at") or c.get("submitted_at", ""), body, words(body), "PR"))
    return items, skipped


def published_size(git: M.Git, merge: str, files: list[str]) -> dict:
    """The size of the update readers got: words changed on the PR's doc pages at merge."""
    added = removed = 0
    for f in files:
        try:
            old = git("show", f"{merge}^1:{f}")
        except Exception:
            old = ""            # a new page
        try:
            new = git("show", f"{merge}:{f}")
        except Exception:
            new = ""            # a deleted page
        a, r = word_change(old, new)
        added, removed = added + a, removed + r
    return {"pages": len(files), "words_added": added, "words_removed": removed, "words_changed": added + removed}


def split_diff(diff: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Added and deleted lines per file of a `-U0` diff, for any file (metrics.parse_diff keeps doc files only)."""
    added: dict[str, list[str]] = {}
    deleted: dict[str, list[str]] = {}
    old = new = None
    for line in diff.splitlines():
        if line.startswith("--- "):
            old = M._diff_path(line[4:])
        elif line.startswith("+++ "):
            new = M._diff_path(line[4:])
        elif line.startswith("+") and new:
            added.setdefault(new, []).append(line[1:])
        elif line.startswith("-") and old:
            deleted.setdefault(old, []).append(line[1:])
    return added, deleted


def attach_rework(git: M.Git, merge: str, post: dict, files: list[str]) -> None:
    """For each follow-up PR, the lines this PR added that it changed or removed: rework, not new work beside it."""
    if not files or not post["followups"]:
        return
    mine, _ = split_diff(git("diff", "-U0", "--no-renames", f"{merge}^1", merge, "--", *files))
    for f in post["followups"]:
        _, later_deleted = split_diff(git("show", "-U0", "--no-renames", "--format=", f["sha"], "--", *files))
        f["rework_lines"] = M.fix_overlap(mine, later_deleted)


def tooling_size(git: M.Git, merge: str) -> dict:
    numstat = git("diff", "--numstat", "--no-renames", f"{merge}^1", merge)
    heads = {}
    for row in numstat.splitlines():
        path = row.split("\t", 2)[2]
        try:
            heads[path] = git("show", f"{merge}:{path}")[:800]
        except Exception:
            heads[path] = ""        # deleted
    return tooling_size_from(numstat, heads)


def branch_edits(git: M.Git, pr: int, merge: str) -> dict:
    head = git.fetch_pr(pr)
    base = git.merge_base(head, f"{merge}^1")
    commits = git.commits(base, head)
    human = [c for c in commits if not c["claude"]]
    return {"commits": len(commits), "hand_commits": len(human),
            "bot_without_trailer": [c["sha"][:9] for c in commits if c.get("mismatch")],
            "hand_doc_lines": sum(c["doc_lines"] for c in human),
            "doc_lines": sum(c["doc_lines"] for c in commits)}


def claim_coverage(git: M.Git, pr: int, merge: str, post: dict, files: list[str]) -> dict:
    """Claims from extract-testable-claims, against the evidence records and the page tests that check them.

    Page tests count when the PR adds them, or a commit in the post-merge window adds them to its pages."""
    listing = git("ls-tree", "-r", "--name-only", "origin/v0", CLAIMS_DIR).splitlines()
    claims_path, scored_path, records = claim_files(listing, pr)
    load = (lambda p: json.loads(git("show", f"origin/v0:{p}")) if p else None)
    tests = added_tests(git.diff(f"{merge}^1", merge))
    for c in post["direct"] + post["followups"]:
        tests |= added_tests(git("show", "-U0", "--format=", c["sha"], "--", *files))
    return {**coverage(load(claims_path), load(scored_path), len(records), len(tests)),
            "test_ids": sorted(tests), "record_files": records}


def post_merge(git: M.Git, pr: int, merge: str, merged_at: datetime, files: list[str]) -> dict:
    if not files:
        return {"direct": [], "followups": [], "until": "", "open": False}
    until = merged_at + timedelta(days=POST_MERGE_DAYS)
    git("fetch", "-q", "origin", "v0")
    # --no-merges: a merge of external/v0 re-delivers squash merges already counted on their own
    log = git("log", "--no-merges", "--reverse", "--date-order", f"--until={until.isoformat()}",
              "--format=%x1e%H%x1f%cI%x1f%s%x1f%ae%x1f%b%x1f", "--numstat", f"{merge}..origin/v0", "--", *files)
    _, candidates = post_merge_commits(log, pr)
    tests_only = {f["pr"] for f in candidates
                  if markup_only(git("show", "-U0", "--format=", f["sha"], "--", *files))}
    direct, followups = post_merge_commits(log, pr, tests_only)
    if markup_only(git.diff(f"{merge}^1", merge)):
        direct = []     # a tests-only PR: edits to the page's prose belong to the PR that wrote it
    for d in direct:
        touched = set(git("show", "--name-only", "--format=", d["sha"]).splitlines())
        d["words"] = published_size(git, d["sha"], [f for f in files if f in touched])["words_changed"]
    return {"direct": direct, "followups": followups, "until": until.date().isoformat(),
            "open": datetime.now(timezone.utc) < until}


# ---------- report ----------

def render(rec: dict) -> str:
    p = rec["prompts"]
    c = rec["comments"]
    pm = rec["post_merge"]
    b = rec["branch"]
    tooling = rec.get("kind") == "tooling"
    lines = [f"# Effort for #{rec['pr']}: {rec['title']}", ""]
    window = (f"post-merge window open until {pm['until']}, so rerun after that for the final count"
              if pm["open"] else f"post-merge window closed {pm['until']}")
    stamps = sorted(i["ts"] for i in p["items"] + c["items"] if i["ts"])
    start = f"First prompt or comment {stamps[0][:10]}, merged" if stamps else "Merged"
    lines += [f"{start} {rec['merged'][:10]}. {len(rec['sessions'])} session(s); {window}.", ""]
    lines += size_check_lines(rec)
    lines += size_lines(rec)

    def count(kind_tally, kind):
        t = kind_tally[kind]
        return f"{t['count']} | {t['words']} words"

    pt, ct = p["tally"], c["tally"]
    counted = [k for k in KINDS if k != "unrelated"]
    p_n = sum(pt[k]["count"] for k in counted)
    p_w = sum(pt[k]["words"] for k in counted)
    c_n = sum(ct[k]["count"] for k in counted)
    c_w = sum(ct[k]["words"] for k in counted)
    lines += ["| What you did | Count | Size |", "|---|---|---|",
              f"| Prompts in Claude Code | {p_n} | {p_w} words |"]
    for k in counted:
        if pt[k]["count"]:
            lines.append(f"| ↳ {k.replace('_', ' ')} | {count(pt, k)} |")
    lines.append(f"| PR comments | {c_n} | {c_w} words |")
    for k in counted:
        if ct[k]["count"]:
            lines.append(f"| ↳ {k.replace('_', ' ')} | {count(ct, k)} |")
    lines += [f"| Shell commands you ran in sessions | {p['shell']} | |",
              f"| Hand commits on the branch | {b['hand_commits']} of {b['commits']} | {b['hand_doc_lines']} doc lines |",
              f"| Post-merge edits straight to v0 | {len(pm['direct'])} | "
              f"{sum(d.get('words', 0) for d in pm['direct'])} words changed |",
              (f"| Rework: this PR's lines that follow-up PRs changed or removed | "
               f"{sum(1 for d in pm['followups'] if d.get('rework_lines'))} PR(s) | {rework(pm)} lines |"
               if tooling else
               f"| Follow-up PRs on the same pages | {len(pm['followups'])} | "
               f"{sum(d['lines'] for d in pm['followups'])} lines |"), ""]
    if not tooling:
        lines += [claims_line(rec.get("claims")), ""]

    if pt["unrelated"]["count"] or ct["unrelated"]["count"]:
        lines += [f"Left out as unrelated to this PR: {pt['unrelated']['count']} prompt(s) and "
                  f"{ct['unrelated']['count']} comment(s).", ""]
    if b.get("bot_without_trailer"):
        lines += [f"Check by hand: {len(b['bot_without_trailer'])} commit(s) authored by the bot without Claude's trailer "
                  f"({', '.join(b['bot_without_trailer'])}), counted as Claude's.", ""]
    if c["claude_replies_skipped"]:
        lines += [f"Left out as Claude's replies posted under your account: {c['claude_replies_skipped']} comment(s).", ""]
    for d in pm["direct"]:
        lines.append(f"- Post-merge: {d['date'][:10]} {d['sha']} {d['subject']} ({d.get('words', 0)} words changed)")
    for d in pm["followups"]:
        if tooling:
            lines.append(f"- Follow-up: #{d['pr']} {d['subject']} (changed or removed {d.get('rework_lines', 0)} of "
                         f"this PR's lines; {d['lines']} lines changed on these files in all)")
        else:
            lines.append(f"- Follow-up candidate: #{d['pr']} {d['subject']} ({d['lines']} lines on these pages)")
    if pm["direct"] or pm["followups"]:
        lines.append("")

    unsettled = [i for i in p["items"] + c["items"] if i["kind"] == "unsettled"]
    if unsettled:
        lines += ["Not sorted into a kind, still counted in the totals:", ""]
        lines += [f"- {i['words']} words, {i['source']}: {_short(i['text'])}" for i in unsettled]
        lines.append("")
    biggest = sorted(p["items"] + c["items"], key=lambda i: -i["words"])[:5]
    if biggest:
        lines += ["Largest things you typed:", ""]
        for i in biggest:
            lines.append(f"- {i['words']} words, {i['source']}, {i['kind'].replace('_', ' ')}: {_short(i['text'])}")
        lines.append("")
    return "\n".join(lines)


def feature_cell(r: dict | None) -> str | None:
    """A feature difficulty rating as its size and drivers, such as `L: complex, broad-impact`."""
    if not r:
        return None
    return r["size"] + (f": {', '.join(r['drivers'])}" if r.get("drivers") else "")


def satisfaction_cell(r: dict | None) -> str | None:
    """Frances's satisfaction as its score and whether it passes, such as `0.8, pass`."""
    if not r:
        return None
    return f"{r['score']:g}, " + ("pass" if r["score"] >= PASSING else "fail")


def size_check_lines(rec: dict) -> list[str]:
    """Both of Claude's guesses and Frances's ratings, shown on every report, even before any is given.
    Records from before the feature difficulty rating show it as none yet."""
    g, v = rec.get("guess"), rec.get("verdict")
    fg, fv = rec.get("feature_guess"), rec.get("feature_verdict")
    guess = f"{g['size']}. {g['why']}" if g else "none yet"
    mine = (v.get("size") or v.get("feels")) if v else None  # older records kept about-right, more, or less
    return [f"Claude's size guess: {guess}",
            f"Your size: {mine or 'none yet'}" + (f" ({v['note']})" if v and v.get("note") else ""),
            f"Claude's feature difficulty guess: " + (f"{feature_cell(fg)}. {fg['why']}" if fg else "none yet"),
            f"Your feature difficulty: {feature_cell(fv) or 'none yet'}",
            f"Your satisfaction with the whole experience: {satisfaction_cell(rec.get('satisfaction')) or 'none yet'}",
            ""]


def rework(pm: dict) -> int:
    return sum(d.get("rework_lines", 0) for d in pm["followups"])


def size_unit(rec: dict) -> tuple[int, str]:
    """The PR's size and its unit: words changed for a docs PR, lines changed for a tooling PR."""
    size = rec.get("size") or {}
    if rec.get("kind") == "tooling":
        return size.get("lines_changed", 0), "line"
    return size.get("words_changed", 0), "word"


def typed_and_corrections(rec: dict) -> tuple[int, int]:
    p, c = rec["prompts"]["tally"], rec["comments"]["tally"]
    counted = [k for k in KINDS if k != "unrelated"]
    return (sum(p[k]["words"] + c[k]["words"] for k in counted),
            p["correction"]["count"] + c["correction"]["count"])


def size_lines(rec: dict) -> list[str]:
    size = rec.get("size")
    if not size:
        return []
    n, unit = size_unit(rec)
    if rec.get("kind") == "tooling":
        out = [f"Tooling PR (changes no docs pages). Size: {n:,} lines changed in {size['files']} file(s): "
               f"{size['code_lines']:,} code and config, {size['prose_lines']:,} prose such as skills and design docs. "
               f"Not counted: {size['skipped_files']} generated or bookkeeping file(s).", ""]
    else:
        out = [f"Size of the update: {n:,} words changed on {size['pages']} page(s) "
               f"({size['words_added']:,} added, {size['words_removed']:,} removed).", ""]
    typed, corrections = typed_and_corrections(rec)
    if n:
        out += [f"Per {unit} changed: you typed {typed / n:.2f} words, and made {per_1000(corrections, n):g} "
                f"corrections per 1,000 {unit}s changed. A correction is one prompt or comment, however many "
                "fixes it asks for.", ""]
    return out


def claims_line(cl: dict | None) -> str:
    if not cl:
        return "Claim coverage: not measured."
    tested = f"{cl['covered']} tested ({cl['records']} evidence records, {cl['page_tests']} page tests)"
    if cl["claims"] is None:
        return (f"Claim coverage: unknown, because no claims list was saved for this PR; {tested}. "
                f"extract-testable-claims saves it to {CLAIMS_DIR}/pr-<N>-<feature>/claims/.")
    out = f"Claim coverage: {cl['percent']}% of {cl['claims']} claims"
    if cl["worth_testing"] is not None:
        out += f", {cl['percent_worth_testing']}% of the {cl['worth_testing']} Jev scored worth testing"
    return f"{out}; {tested}."


def _short(text: str, n: int = 100) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    return t if len(t) <= n else t[: n - 1] + "…"


def fmt(v) -> str:
    return "–" if v is None else f"{v:g}"


def render_list(records: list[dict]) -> str:
    """One row per PR. Docs PRs are sized in words changed and tooling PRs in lines changed, so compare
    ratios within a kind, not across kinds."""
    rows = ["| PR | Run | Kind | Merged | Size | Prompts | Words you typed | Typed per unit | Corrections | "
            "Per 1,000 units | Comments | Post-merge | Claims tested | Claude's size | Your size | "
            "Claude's feature difficulty | Your feature difficulty | Your satisfaction |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(records, key=lambda r: (r.get("kind", "docs"), r["merged"], runs.name(runs.label_of(r)))):
        pt, ct = r["prompts"]["tally"], r["comments"]["tally"]
        counted = [k for k in KINDS if k != "unrelated"]
        pm = r["post_merge"]
        tooling = r.get("kind") == "tooling"
        n, unit = size_unit(r)
        typed, corrections = typed_and_corrections(r)
        if tooling:
            after = f"{rework(pm):,} rework lines"
            tested = "–"
        else:
            after = f"{sum(d.get('words', 0) for d in pm['direct']):,} words"
            cl = r.get("claims") or {}
            tested = f"{cl['percent']}%" if cl.get("percent") is not None else "unknown"
        if pm["open"]:
            after += " (open)"
        rows.append("| #{} | {} | {} | {} | {:,} {}s | {} | {:,} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            r["pr"], runs.name(runs.label_of(r)), "tooling" if tooling else "docs", r["merged"][:10], n, unit,
            sum(pt[k]["count"] for k in counted),
            typed, fmt(round(typed / n, 2) if n else None),
            corrections, fmt(per_1000(corrections, n)),
            sum(ct[k]["count"] for k in counted),
            after, tested, (r.get("guess") or {}).get("size") or "–",
            (r.get("verdict") or {}).get("size") or (r.get("verdict") or {}).get("feels") or "–",
            feature_cell(r.get("feature_guess")) or "–", feature_cell(r.get("feature_verdict")) or "–",
            satisfaction_cell(r.get("satisfaction")) or "–"))
    return "\n".join(rows) + "\n"


# ---------- commands ----------

def measure(pr: int, repo: Path) -> dict:
    git = M.Git(repo)
    info = json.loads(M.run(["gh", "pr", "view", str(pr), "-R", M.DOCS_REPO, "--json",
                             "number,title,mergedAt,mergeCommit,files"]))
    if not info.get("mergedAt"):
        raise SystemExit(f"#{pr} isn't merged")
    merge = info["mergeCommit"]["oid"]
    files = [f["path"] for f in info["files"]]
    doc_files = [f for f in files if M.is_doc_file(f)]

    named: set[str] = set()
    for f in files:
        if f.endswith("checklist.md") or f.endswith(".claude-session"):
            try:
                named |= set(UUID.findall(git("show", f"{merge}:{f}")))
            except Exception:
                pass
    sessions = find_sessions(pr, named)

    prompts: list[Item] = []
    shell: list[str] = []
    posted: list[str] = []
    for sid, (path, linked) in sorted(sessions.items()):
        records = read_jsonl(path)
        its, sh = session_prompts(records, sid, pr, linked)
        prompts += its
        shell += sh
        posted += [norm(s) for r in records for s in tool_strings(r)]
    comments, skipped = collect_comments(pr, writer_login(), posted)

    classify(prompts, info["title"])
    classify(comments, info["title"])
    merged_at = M.ts(info["mergedAt"])
    kind = pr_kind(files)
    if kind == "docs":
        size = published_size(git, merge, doc_files)
        post = post_merge(git, pr, merge, merged_at, doc_files)
        claims = claim_coverage(git, pr, merge, post, doc_files)
    else:
        size = tooling_size(git, merge)
        counted_files = size.pop("counted")
        post = post_merge(git, pr, merge, merged_at, counted_files)
        attach_rework(git, merge, post, counted_files)
        claims = None
    return {
        "kind": kind,
        "pr": pr, "title": info["title"], "merged": info["mergedAt"],
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": MODEL,
        "sessions": [{"id": s, "linked": l, "transcript": str(p)} for s, (p, l) in sorted(sessions.items())],
        "prompts": {"tally": tally(prompts), "shell": len(shell), "items": [asdict(i) for i in prompts]},
        "comments": {"tally": tally(comments), "claude_replies_skipped": skipped,
                     "items": [asdict(i) for i in comments]},
        "branch": branch_edits(git, pr, merge),
        "size": size,
        "post_merge": post,
        "claims": claims,
        **{k: None for k in RATINGS},
    }


def drivers(text: str) -> list[str]:
    """`complex,broad-impact` as a list, refusing a name outside DRIVERS."""
    names = [d.strip() for d in text.split(",") if d.strip()]
    bad = [d for d in names if d not in DRIVERS]
    if bad:
        raise argparse.ArgumentTypeError(f"{', '.join(bad)}: not a driver; use {', '.join(DRIVERS)}")
    return names


def score(text: str) -> float:
    """A satisfaction score, refusing anything outside 0 to 1."""
    try:
        v = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text}: not a number from 0 to 1")
    if not 0 <= v <= 1:
        raise argparse.ArgumentTypeError(f"{text}: not a number from 0 to 1")
    return v


def record_path(pr: int, run: runs.Run | str | None = None) -> Path:
    return runs.record_path(store_dir(), pr, runs.as_run(run).label)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    saving = argparse.ArgumentParser(add_help=False)
    saving.add_argument("--run", help="override the run the worktree's marker sets: a label, or `main`; refused "
                                      "when it disagrees with the marker")
    r = sub.add_parser("report", parents=[saving])
    r.add_argument("pr", type=int)
    r.add_argument("--replay", action="store_true", help="answer only from recorded Jev responses")
    r.add_argument("--repo", type=Path, default=HERE.parents[1])
    g = sub.add_parser("guess", parents=[saving])
    g.add_argument("pr", type=int)
    g.add_argument("size", choices=SIZES)
    g.add_argument("why")
    fg = sub.add_parser("guess-feature", parents=[saving])
    fg.add_argument("pr", type=int)
    fg.add_argument("size", choices=SIZES)
    fg.add_argument("why")
    fg.add_argument("--drivers", type=drivers, default=[], help=f"comma-separated, from: {', '.join(DRIVERS)}")
    v = sub.add_parser("verdict", parents=[saving])
    v.add_argument("pr", type=int)
    v.add_argument("size", choices=SIZES)
    v.add_argument("rest", nargs="*", metavar="[feature-size] [note]")
    v.add_argument("--drivers", type=drivers, default=[], help=f"comma-separated, from: {', '.join(DRIVERS)}")
    v.add_argument("--satisfaction", type=score, help=f"her satisfaction with the whole experience, 0 to 1; "
                                                     f"{PASSING:g} passes")
    ls = sub.add_parser("list")
    ls.add_argument("--run", action="append", help="show only this run; repeatable; `main` is the main run")
    args = ap.parse_args(argv)
    if args.cmd == "verdict":
        rest = list(args.rest)
        args.feature = rest.pop(0) if rest and rest[0] in SIZES else None
        if len(rest) > 1:
            ap.error("verdict takes <size> [feature-size] [note]; quote the note")
        args.note = rest[0] if rest else ""
        if args.drivers and not args.feature:
            ap.error("--drivers goes with a feature size")

    try:
        if args.cmd == "list":
            only = runs.filter_names(args.run)
            recs = [{**dict.fromkeys(RATINGS), **json.loads(p.read_text())}
                    for label, p in runs.all_records(store_dir()) if runs.wanted(label, only)]
            print(render_list(recs) if recs else "No records yet.", end="")
            return 0
        run = runs.resolve(args.run, Path.cwd(), args.pr)
    except runs.RunError as e:
        raise SystemExit(f"effort.py: {e}")

    path = record_path(args.pr, run)
    check_private(store_dir())
    print(runs.saving_line(run, args.pr))
    if args.cmd in ("guess", "guess-feature", "verdict"):
        if not path.exists():
            raise SystemExit(f"effort.py: no effort record for #{args.pr} in {runs.name_of(run.label)}; run the "
                             "report first")
        rec = json.loads(path.read_text())
        try:
            runs.stamp(rec, run, args.pr)
        except runs.RunError as e:
            raise SystemExit(f"effort.py: {e}")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if args.cmd == "guess":
            rec["guess"] = {"size": args.size, "why": args.why, "at": now}
            said = f"Claude sized it {args.size}"
        elif args.cmd == "guess-feature":
            rec["feature_guess"] = {"size": args.size, "why": args.why, "drivers": args.drivers, "at": now}
            said = f"Claude rated the feature {args.size}"
        else:
            if args.feature:
                missing = [c for c, k in (("guess", "guess"), ("guess-feature", "feature_guess")) if not rec.get(k)]
                if missing:  # her answer would no longer be blind to a guess saved after it
                    raise SystemExit(f"effort.py: save Claude's {' and '.join(missing)} for #{args.pr} before "
                                     "asking for her sizes")
                rec["feature_verdict"] = {"size": args.feature, "drivers": args.drivers, "at": now}
            rec["verdict"] = {"size": args.size, "note": args.note, "at": now}
            if args.satisfaction is not None:
                rec["satisfaction"] = {"score": args.satisfaction, "at": now}
            said = f"Frances sized it {args.size}" + (f", feature {args.feature}" if args.feature else "")
            if args.satisfaction is not None:
                said += f", satisfaction {satisfaction_cell(rec['satisfaction'])}"
        path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n")
        print(f"saved: #{args.pr} {said}")
        publish(store_dir(), runs.commit_message(args.pr, run.label, said))
        return 0

    old = json.loads(path.read_text()) if path.exists() else {}
    try:  # before measuring, so a record of another run is refused before the Jev calls
        stamped = runs.stamp(old, run, args.pr).get("run")
    except runs.RunError as e:
        raise SystemExit(f"effort.py: {e}")
    recordings = str(store_dir() / "jev-recordings")
    os.environ["JEV_REPLAY" if args.replay else "JEV_RECORD"] = recordings
    rec = measure(args.pr, args.repo)
    rec.update({k: old.get(k) for k in RATINGS})   # a rerun keeps every guess and rating
    if stamped:
        rec["run"] = stamped
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n")
    print(render(rec), end="")
    print(f"\nRecord: {path}", file=sys.stderr)
    publish(store_dir(), runs.commit_message(args.pr, run.label, "effort report"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
