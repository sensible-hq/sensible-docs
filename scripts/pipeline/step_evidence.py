#!/usr/bin/env python3
"""Check the evidence that a pipeline-for-pr step ran, from the session transcript, the repo, and the checklist.

The agent running the pipeline doesn't judge its own work here: this script reads what happened and prints an
evidence block with a link for each check, which the handoff report carries. What each step needs is in
.claude/skills/pipeline-for-pr/evidence.yaml; the design is in design/pipeline-step-evidence/design.md.

Usage:
  step_evidence.py --checklist <checklist.md> [--transcript <session.jsonl>] [--step N] [--json]

Reads the transcript of every session ID on the checklist, found under ~/.claude/projects/ or, with --transcript,
beside that file. A step that hasn't started gets a one-line status instead of a block. Exits 0 when every check
passes or the step hasn't started, 1 when any check is missing or unverified, 2 on bad input.
"""
import argparse
import fnmatch
import glob
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
SPEC = REPO / ".claude/skills/pipeline-for-pr/evidence.yaml"
TEMPLATE = SPEC.parent / "checklist-template.md"
BASE = os.environ.get("PIPELINE_BASE_REF", "origin/v0")
DOCS_REPO = os.environ.get("DOCS_REPO", "sensible-hq/sensible-docs")

HEADER_RE = re.compile(r"^# Checklist: pipeline for sensible#(\d+)", re.M)
STEP_RE = re.compile(r"^- \[([ xX])\] \*\*(\d+)\.\s*(.*?)\*\*")
FIELD_RE = re.compile(r"^(\s+)- ([^:]+?):(.*)$")
PLACEHOLDER_RE = re.compile(r"<[a-z][a-z -]*>|<[^>]*once step")
# Whole-file reads in a shell command: cat, less, more, or bat at the start of a command, and the arguments up to the
# next separator or redirect. Not sed, head, or tail, which can show part of a file.
READ_CMD_RE = re.compile(r"(?:^|[;&|(]|\n)\s*(?:cat|less|more|bat)\s+([^;&|\n()<>]*)")
GLOB_CHARS = re.compile(r"[*?\[]")
READ_TOOL_LIMIT = 2000  # lines the Read tool shows when a call gives no limit


@dataclass
class Result:
    status: str  # pass, missing, unverified
    label: str
    detail: str = ""
    link: str = ""


@dataclass
class Event:
    ts: datetime
    file: Path
    line: int
    kind: str  # read, partial_read, bash, skill, text, tool
    value: str  # the file, command, skill, or text; for a tool, its name
    input: str = ""  # for a tool, its input as JSON; for a partial read, its offset and limit as JSON

    @property
    def link(self) -> str:
        return f"{self.file}:{self.line}"


# --- checklist ---------------------------------------------------------------------------------------------

@dataclass
class Step:
    number: int
    title: str
    ticked: bool
    line: int
    fields: list  # (name, filled, line, value)
    skipped: bool


def header_value(text: str, name: str) -> str | None:
    m = re.search(rf"^{re.escape(name)}:\s*(.*)$", text, re.M)
    if not m or not m.group(1).strip() or PLACEHOLDER_RE.search(m.group(1)):
        return None
    return m.group(1).strip()


def parse_text(text: str) -> list[Step]:
    lines = text.splitlines()
    steps: list[Step] = []
    for i, line in enumerate(lines, 1):
        sm = STEP_RE.match(line)
        if sm:
            steps.append(Step(int(sm.group(2)), sm.group(3).strip(), sm.group(1) != " ", i, [], False))
            continue
        fm = FIELD_RE.match(line)
        if fm and steps:
            indent, name, value = len(fm.group(1)), fm.group(2).strip(), fm.group(3).strip()
            nxt = lines[i] if i < len(lines) else ""
            nested = len(nxt) - len(nxt.lstrip()) > indent and nxt.strip().startswith("-")
            filled = bool(value) and not PLACEHOLDER_RE.search(value) or nested
            if name.lower() == "skipped":
                steps[-1].skipped = filled
            else:
                steps[-1].fields.append((name, filled, i, value))
    return steps


def parse_checklist(path: Path) -> dict:
    text = path.read_text()
    m = HEADER_RE.search(text)
    if not m:
        raise ValueError(f"{path} isn't a pipeline-for-pr checklist")
    steps = parse_text(text)
    pr = header_value(text, "Docs PR")
    ids = header_value(text, "Claude Code session ID") or ""
    return {
        "path": path,
        "engine_pr": m.group(1),
        "docs_pr": (re.search(r"#(\d+)", pr or "") or [None, None])[1],
        "branch": (header_value(text, "Docs branch") or "").strip("`") or None,
        "session_ids": [s.strip() for s in ids.split(",") if s.strip()],
        "steps": steps,
    }


def current_step(checklist: dict) -> Step | None:
    return next((s for s in checklist["steps"] if not s.ticked and not s.skipped), None)


# --- transcript --------------------------------------------------------------------------------------------

def parse_ts(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def load_events(paths: list[Path]) -> list[Event]:
    events = []
    for path in paths:
        try:
            handle = path.open()
        except OSError:
            continue
        with handle:
            for n, raw in enumerate(handle, 1):
                try:
                    rec = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if rec.get("type") != "assistant":
                    continue
                ts = parse_ts(rec.get("timestamp"))
                content = (rec.get("message") or {}).get("content") or []
                if ts is None or not isinstance(content, list):
                    continue
                for item in content:
                    if item.get("type") == "text":
                        events.append(Event(ts, path, n, "text", item.get("text", "")))
                    elif item.get("type") == "tool_use":
                        inp = item.get("input") or {}
                        kind, value = {
                            # A Read with offset or limit saw part of the file. Parts that together cover every
                            # line count as a full read; see first_full_read.
                            "Read": ("partial_read" if inp.get("offset") or inp.get("limit") else "read",
                                     inp.get("file_path", "")),
                            "Bash": ("bash", inp.get("command", "")),
                            "Skill": ("skill", inp.get("skill", "")),
                        }.get(item.get("name"), (None, None))
                        if kind == "partial_read":
                            span = {"offset": inp.get("offset"), "limit": inp.get("limit")}
                            events.append(Event(ts, path, n, kind, value or "", json.dumps(span)))
                        elif kind:
                            events.append(Event(ts, path, n, kind, value or ""))
                        elif item.get("name"):
                            # Any other tool, such as an MCP search: its name and its input, for `tool` checks.
                            events.append(Event(ts, path, n, "tool", item["name"], json.dumps(inp, sort_keys=True)))
    events.sort(key=lambda e: e.ts)
    return events


def transcripts(checklist: dict, transcript: Path | None) -> list[Path]:
    """This session's transcript, plus the transcript of every session ID on the checklist. Without a transcript
    path, IDs are looked up under ~/.claude/projects/."""
    if transcript:
        paths = [transcript.parent / f"{sid}.jsonl" for sid in checklist["session_ids"]] + [transcript]
    else:
        projects = Path(os.environ.get("CLAUDE_PROJECTS_DIR", Path.home() / ".claude/projects"))
        paths = [p for sid in checklist["session_ids"] for p in sorted(projects.glob(f"*/{sid}.jsonl"))]
    return list(dict.fromkeys(paths))


def names_path(arg: str, path: str) -> bool:
    """Does a shell argument name the repo-relative path? It matches on the path's last components, so an absolute
    path or one through a variable counts, and a shell glob such as `.claude/style-guide/*.md` names every file it
    matches."""
    parts, want = [c for c in arg.split("/") if c not in ("", ".")], path.split("/")
    if len(parts) < len(want):
        return False
    return all(fnmatch.fnmatchcase(w, a) for w, a in zip(want, parts[-len(want):]))


def shell_reads(command: str) -> list[str]:
    """The file arguments of every whole-file read in a shell command."""
    args = []
    for m in READ_CMD_RE.finditer(command):
        try:
            words = shlex.split(m.group(1))
        except ValueError:
            words = m.group(1).split()
        args += [w for w in words if not w.startswith("-")]
    return args


def same_file(value: str, path: str) -> bool:
    return value.endswith("/" + path) or value == path


def is_read(event: Event, path: str) -> bool:
    """Is the event a whole-file read of the path in one call?"""
    skill = path.split("/")[2] if path.startswith(".claude/skills/") and path.endswith("/SKILL.md") else None
    if event.kind == "read":
        return same_file(event.value, path)
    if event.kind == "bash":
        return any(names_path(arg, path) for arg in shell_reads(event.value))
    return event.kind == "skill" and skill is not None and event.value.split(":")[-1] == skill


def line_count(path: str, roots: list[Path]) -> int | None:
    for root in roots:
        try:
            return len((root / path).read_text(errors="replace").splitlines())
        except OSError:
            continue
    return None


def in_window(ts: datetime, lo: datetime | None, hi: datetime | None, after: bool = False) -> bool:
    """Is ts in [lo, hi)? With after, ts must be strictly after lo."""
    return (lo is None or ts > lo or (ts == lo and not after)) and (hi is None or ts < hi)


@dataclass
class FullRead:
    began: Event  # the read, or the first of the partial Reads that make it up
    done: Event  # the read, or the partial Read that covered the last unread line


def first_full_read(events: list[Event], path: str, lo: datetime | None, hi: datetime | None, roots: list[Path],
                    after: bool = False) -> FullRead | None:
    """The first full read of the path in [lo, hi): one whole-file read, or a set of partial Reads that together
    cover every line of the file as it is in the repo now. A partial Read covers `limit` lines from line `offset`."""
    total = line_count(path, roots)
    seen: set[int] = set()
    began = None
    for e in events:
        if not in_window(e.ts, lo, hi, after):
            continue
        if is_read(e, path):
            return FullRead(began or e, e)
        if e.kind == "partial_read" and total and same_file(e.value, path):
            span = json.loads(e.input or "{}")
            first = max(int(span.get("offset") or 1), 1)
            seen.update(range(first, first + int(span.get("limit") or READ_TOOL_LIMIT)))
            began = began or e
            if seen.issuperset(range(1, total + 1)):
                return FullRead(began, e)
    return None


def opens_window(c: dict) -> bool:
    """A step's own skill files open its window. Other reads, such as the style guides, don't."""
    return (c["kind"] == "read" and c.get("opens_window", True) and not GLOB_CHARS.search(c["path"])
            and not FIELD_PLACEHOLDER_RE.search(c["path"]))


@dataclass
class Window:
    start: datetime | None  # when the step's window opens; the previous step's start if it hasn't started
    end: datetime | None  # when the next step that started opened its window, or None
    hit: FullRead | None  # the read that opened the window


def step_windows(spec: dict, events: list[Event], roots: list[Path], upto: int) -> dict[int, Window]:
    """For each step up to `upto`, when its window opens and closes. A step's window opens at the first full read of
    any of its skill files after the previous step's window opened, so a later step can't reuse an earlier step's
    read of the same file. It closes when the next step that has started opens its window, so a later step's work
    doesn't count for an earlier step. Steps after `upto`, the current step, haven't been reached on the checklist,
    so they don't close a window: step 5 reads update-docs-from-pr as step 1 does, and step 1's read mustn't open
    step 5."""
    windows, start = {}, None
    for n in sorted(k for k in spec if k <= upto):
        reads = [first_full_read(events, c["path"], start, None, roots, after=True) for c in spec[n] if opens_window(c)]
        hit = min((r for r in reads if r), key=lambda r: r.began.ts, default=None)
        if hit:
            start = hit.began.ts
        windows[n] = Window(start, None, hit)
    numbers = sorted(windows)
    for i, n in enumerate(numbers):
        later = [windows[m] for m in numbers[i + 1:] if windows[m].hit]
        windows[n].end = later[0].start if later else None
    return windows


def template_fields() -> dict[int, set[str]]:
    """Per step, the checklist fields the template already fills, such as the draft's path. Filling one of these
    doesn't show the step has started."""
    try:
        lines = TEMPLATE.read_text().splitlines()
    except OSError:
        return {}
    out, step = {}, None
    for line in lines:
        if sm := STEP_RE.match(line):
            step = out.setdefault(int(sm.group(2)), set())
        elif (fm := FIELD_RE.match(line)) and step is not None and fm.group(3).strip():
            step.add(fm.group(2).strip())
    return out


def started(step: Step, spec: dict, window: Window | None) -> bool:
    """Has the step started? It has when it's ticked, when its window opened, when it has no skill file to read, or
    when a checklist field the template leaves empty has been filled."""
    checks = spec.get(step.number, [])
    if step.ticked or (window and window.hit) or not any(opens_window(c) for c in checks):
        return True
    prefilled = template_fields().get(step.number, set())
    return any(filled and name not in prefilled for name, filled, _, _ in step.fields)


# --- checks ------------------------------------------------------------------------------------------------

class Missing(Exception):
    pass


def fill(template: str, checklist: dict, regex: bool = False) -> str:
    def sub(m):
        value = checklist.get(m.group(1))
        if value is None:
            raise Missing(f"no {m.group(1).replace('_', ' ')} on the checklist yet")
        return re.escape(value) if regex else value
    return re.sub(r"\{(engine_pr|docs_pr|branch)\}", sub, template)


FIELD_PLACEHOLDER_RE = re.compile(r"\{field:([^}]+)\}")


def field_paths(checklist: dict, name: str) -> list[str]:
    """The paths in backticks in the checklist field with this name, in any step. A step's outputs are listed this
    way, so the checklist is an index of the files each step wrote. Template placeholders don't count."""
    for step in checklist["steps"]:
        for field, _, _, value in step.fields:
            if field == name:
                # Backticked text that looks like a path: it has a slash or ends in an extension, so a heading
                # such as `# Examples` in the same field isn't taken for one.
                paths = [v for v in re.findall(r"`([^`]+)`", value)
                         if not PLACEHOLDER_RE.search(v) and ("/" in v or re.search(r"\.\w+$", v))]
                if paths:
                    return paths
    raise Missing(f"no path in the checklist's `{name}:` field yet")


def expand(template: str, checklist: dict) -> list[str]:
    """Fill a path template: {engine_pr}, {docs_pr}, and {branch} from the header, and {field:Name} with each path
    in that checklist field, so one template can stand for several files."""
    m = FIELD_PLACEHOLDER_RE.search(template)
    if not m:
        return [fill(template, checklist)]
    return [p for value in field_paths(checklist, m.group(1))
            for p in expand(template[:m.start()] + value + template[m.end():], checklist)]


def git(*args, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)


def main_root(path: Path) -> Path:
    """The main checkout of the repo the checklist is in. A checklist outside any repo, such as a copy checked by
    hand, uses the repo this script is in."""
    for cwd in (path.parent, REPO):
        out = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=cwd)
        if out.returncode == 0:
            return Path(out.stdout.strip()).parent
    return path.parent


def worktree_for(root: Path, branch: str) -> Path | None:
    out = git("worktree", "list", "--porcelain", cwd=root).stdout
    for block in out.split("\n\n"):
        if f"branch refs/heads/{branch}" in block:
            return Path(block.splitlines()[0].removeprefix("worktree "))
    return None


def when(e: Event) -> str:
    return e.ts.strftime("%Y-%m-%d %H:%M UTC")


def check(c: dict, ctx: dict) -> Result:
    kind, checklist, start, end = c["kind"], ctx["checklist"], ctx["start"], ctx.get("end")
    events = [e for e in ctx["events"] if in_window(e.ts, start, end)]
    try:
        if kind == "read":
            roots = ctx.get("roots") or [REPO]
            if GLOB_CHARS.search(c["path"]) or FIELD_PLACEHOLDER_RE.search(c["path"]):
                # Every file the glob or checklist field names must be read in full during the step.
                label = c.get("label") or f"Read every `{c['path']}`"
                paths = []
                for pattern in expand(c["path"], checklist):
                    if not GLOB_CHARS.search(pattern):
                        paths.append(pattern)
                        continue
                    root = next((r for r in roots if glob.glob(str(r / pattern))), roots[0])
                    paths += sorted(str(Path(f).relative_to(root)) for f in glob.glob(str(root / pattern)))
                if not paths:
                    return Result("missing", label, f"no file matches `{c['path']}`")
                hits = {p: first_full_read(events, p, start, end, roots) for p in paths}
                unread = [p.rsplit("/", 1)[-1] for p, h in hits.items() if not h]
                if unread:
                    return Result("missing", label, f"{len(unread)} of {len(paths)} not read in full: "
                                                    + ", ".join(unread))
                last = max((h.done for h in hits.values()), key=lambda e: e.ts)
                return Result("pass", label, f"{len(paths)} file(s), the last at {when(last)}", last.link)
            label = c.get("label") or f"Read `{c['path']}`"
            # A step with several skill files opens its window at the first one read; each must be read in it.
            # A read that isn't one of the step's skill files, such as a style guide, needs no open window.
            hit = ((ctx["read_hit"] or not opens_window(c))
                   and first_full_read(events, c["path"], start, end, roots))
            if not hit:
                return Result("missing", label, "no full read of the file in this step's part of the transcript")
            return Result("pass", label, when(hit.done), hit.done.link)

        if kind == "bash":
            pattern = re.compile(fill(c["pattern"], checklist, regex=True))
            hit = next((e for e in events if e.kind == "bash" and pattern.search(e.value)), None)
            if not hit:
                return Result("missing", c["label"], f"no command matching `{pattern.pattern}` during this step")
            if c.get("show_command") is False:
                # The command carries what the report mustn't show yet, such as grades given blind.
                return Result("pass", c["label"], "command not shown", hit.link)
            command = " ".join(hit.value.split())
            return Result("pass", c["label"], f"`{command[:70]}{'…' if len(command) > 70 else ''}`", hit.link)

        if kind == "tool":
            name = re.compile(c["name"])
            pattern = re.compile(fill(c["input"], checklist, regex=True)) if c.get("input") else None
            hits = [e for e in events if e.kind == "tool"
                    and name.fullmatch(e.value) and (pattern is None or pattern.search(e.input))]
            # Calls with the same input are one call, so repeating a search doesn't count as a second phrasing.
            distinct = list({e.input: e for e in reversed(hits)}.values())[::-1]
            need = c.get("min", 1)
            if len(distinct) < need:
                return Result("missing", c["label"],
                              f"{len(distinct)} of {need} distinct call(s) to `{name.pattern}` during this step",
                              distinct[0].link if distinct else "")
            return Result("pass", c["label"], f"{len(distinct)} distinct call(s)", distinct[0].link)

        if kind == "file":
            # root: main (the main checkout), worktree (the docs branch's), or any (the worktree, then main), for
            # files that move into the worktree when step 4 creates it, such as the brief.
            where = c.get("root", "main")
            roots = {"main": [ctx["main"]], "worktree": [ctx["worktree"]],
                     "any": [ctx["worktree"], ctx["main"]]}[where]
            roots = [r for r in roots if r is not None]
            if not roots:
                raise Missing("the docs branch has no worktree yet")
            pattern = re.compile(c["contains"]) if "contains" in c else None
            found = []
            for path in expand(c["path"], checklist):
                matches = next((m for r in roots if (m := sorted(glob.glob(str(r / path))))), [])
                if not matches:
                    return Result("missing", c["label"], f"no file matching `{path}`")
                if pattern is None:
                    found.append(f"{matches[0]}:1")
                    continue
                hit = next((f"{m}:{n}" for m in matches
                            for n, line in enumerate(Path(m).read_text(errors="replace").splitlines(), 1)
                            if pattern.search(line)), None)
                if hit is None:
                    return Result("missing", c["label"], f"no line matching `{c['contains']}` in `{path}`",
                                  f"{matches[0]}:1")
                found.append(hit)
            detail = f"{len(found)} file(s)" if pattern is None else ""
            return Result("pass", c["label"], detail, found[0])

        if kind == "cites":
            # The step's output names what it drew on: its `Drew on:` field names each input file.
            step = ctx["step"]
            name = c.get("field", "Drew on")
            line, value = next(((ln, v) for f, _, ln, v in step.fields if f == name), (step.line, ""))
            label = c.get("label") or f"`{name}:` names the step's inputs"
            inputs = [p for template in c["inputs"] for p in expand(template, checklist)]
            unnamed = [p for p in inputs if p.rsplit("/", 1)[-1].rstrip("/") not in value]
            if unnamed:
                return Result("missing", label, "doesn't name " + ", ".join(f"`{p}`" for p in unnamed),
                              f"{checklist['path']}:{line}")
            return Result("pass", label, f"{len(inputs)} input(s)", f"{checklist['path']}:{line}")

        if kind == "commit":
            branch = fill("{branch}", checklist)
            out = git("log", "--format=%h%x09%cI%x09%s", f"{BASE}..{branch}", "--", c["path"], cwd=ctx["main"])
            if out.returncode != 0:
                raise Missing(f"git couldn't read `{BASE}..{branch}`")
            # git log lists newest first; the step's commit is the oldest one in its window, by commit time.
            for row in reversed(out.stdout.splitlines()):
                sha, committed, subject = row.split("\t", 2)
                if in_window(datetime.fromisoformat(committed), start, end):
                    return Result("pass", c["label"], f"{sha} {subject}", f"git show {sha}")
            return Result("missing", c["label"], f"no commit on `{branch}` touching `{c['path']}` during this step")

        if kind == "pr_body":
            pr = fill("{docs_pr}", checklist)
            pattern = re.compile(fill(c["pattern"], checklist, regex=True))
            try:
                out = subprocess.run(["gh", "pr", "view", pr, "--repo", DOCS_REPO, "--json", "body,url"],
                                     capture_output=True, text=True, timeout=20)
                data = json.loads(out.stdout) if out.returncode == 0 else None
            except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
                data = None
            if data is None:
                raise Missing(f"`gh pr view {pr}` failed")
            if pattern.search(data.get("body") or ""):
                return Result("pass", c["label"], "", data.get("url", ""))
            return Result("missing", c["label"], f"PR body doesn't match `{pattern.pattern}`", data.get("url", ""))

        if kind == "checklist":
            step = ctx["step"]
            empty = [(name, line) for name, filled, line, _ in step.fields if not filled]
            label = "Checklist fields filled"
            if not empty:
                return Result("pass", label, f"{len(step.fields)} field(s)", f"{checklist['path']}:{step.line}")
            names = "; ".join(name for name, _ in empty)
            return Result("missing", label, f"empty: {names}", f"{checklist['path']}:{empty[0][1]}")

        raise ValueError(f"unknown check kind {kind!r}")
    except Missing as e:
        return Result("unverified", c.get("label") or f"Read `{c.get('path')}`", str(e))


def prepare(checklist_path: Path, transcript: Path | None) -> dict:
    """Everything the checks of any step need: the spec, the checklist, the transcript events, and the windows."""
    spec = {int(k): v for k, v in yaml.safe_load(SPEC.read_text()).items()}
    checklist = parse_checklist(checklist_path)
    events = load_events(transcripts(checklist, transcript))
    main = main_root(checklist_path)
    worktree = worktree_for(main, checklist["branch"]) if checklist["branch"] else None
    roots = list(dict.fromkeys([r for r in (worktree, main, REPO) if r]))
    return {"spec": spec, "checklist": checklist, "events": events, "main": main, "roots": roots,
            "worktree": worktree}


def outcome_for(base: dict, step: Step) -> dict:
    """The evidence for one step. Windows run up to the current step, or to this step if it's later."""
    spec, current = base["spec"], current_step(base["checklist"])
    upto = max(step.number, current.number if current else max(spec))
    window = step_windows(spec, base["events"], base["roots"], upto).get(step.number)
    head = {"step": step.number, "title": step.title}
    if not started(step, spec, window):
        skills = [c["path"] for c in spec.get(step.number, []) if opens_window(c)]
        return {**head, "started": False, "results": [],
                "status": f"Step {step.number} hasn't started: no read of " + " or ".join(f"`{p}`" for p in skills)
                          + " in its part of the transcript, and none of its checklist fields are filled."}
    ctx = {**base, "start": window.start if window else None, "end": window.end if window else None,
           "read_hit": window.hit if window else None, "step": step}
    return {**head, "started": True, "results": [check(c, ctx) for c in spec.get(step.number, [])]}


def evaluate(checklist_path: Path, transcript: Path | None, step_number: int | None = None) -> dict:
    base = prepare(checklist_path, transcript)
    steps = base["checklist"]["steps"]
    step = (next((s for s in steps if s.number == step_number), None) if step_number else current_step(base["checklist"]))
    if step is None:
        return {"step": None, "results": []}
    return outcome_for(base, step)


ICON = {"pass": "✅", "missing": "❌", "unverified": "⚠️"}


def evidence_id(outcome: dict) -> str:
    payload = json.dumps([outcome["step"], [asdict(r) for r in outcome["results"]]], sort_keys=True)
    return f"evidence-id: step {outcome['step']} · {hashlib.sha256(payload.encode()).hexdigest()[:10]}"


def render(outcome: dict) -> str:
    if not outcome.get("started", True):
        return outcome["status"]
    lines = [f"**Step {outcome['step']} evidence: {outcome['title']}**, checked by `scripts/pipeline/step_evidence.py`",
             ""]
    for r in outcome["results"]:
        parts = [f"{ICON[r.status]} {r.label}"] + [p for p in (r.detail, f"`{r.link}`" if r.link else "") if p]
        lines.append("- " + " · ".join(parts))
    lines += ["", evidence_id(outcome)]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--checklist", type=Path, required=True)
    ap.add_argument("--transcript", type=Path)
    ap.add_argument("--step", type=int)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        outcome = evaluate(args.checklist.resolve(), args.transcript and args.transcript.resolve(), args.step)
    except (OSError, ValueError, yaml.YAMLError) as e:
        print(e, file=sys.stderr)
        return 2
    if outcome["step"] is None:
        print("Every step is ticked or skipped.")
        return 0
    if args.json:
        extra = {"evidence_id": evidence_id(outcome)} if outcome["started"] else {}
        print(json.dumps({**outcome, "results": [asdict(r) for r in outcome["results"]], **extra}, indent=2))
    else:
        print(render(outcome))
    return 0 if all(r.status == "pass" for r in outcome["results"]) else 1


if __name__ == "__main__":
    sys.exit(main())
