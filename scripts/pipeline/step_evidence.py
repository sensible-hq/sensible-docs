#!/usr/bin/env python3
"""Check the evidence that a pipeline-for-pr or changelog step ran, from the session transcript, the repo, and the
checklist.

The agent running the pipeline doesn't judge its own work here: this script reads what happened and prints an
evidence block with a link for each check, which the handoff report carries. What each step needs is in
.claude/skills/pipeline-for-pr/evidence.yaml, or .claude/skills/changelog/evidence.yaml for a changelog run's
checklist; the design is in design/pipeline-step-evidence/design.md.

Usage:
  step_evidence.py --checklist <checklist.md> [--transcript <session.jsonl>] [--step N] [--json]

Reads the transcript of every session ID on the checklist, found under ~/.claude/projects/ or, with --transcript,
beside that file. A step that hasn't started gets a one-line status instead of a block. Exits 0 when every check
passes, is skipped on purpose, or the step hasn't started, 1 when any check is missing or unverified, 2 on bad input.

An experiment run's checklist names its label on an `Experiment run:` line, and lists what it skips on purpose under
`Skipped on purpose:`, each a step (`step 7`), a resource (`vale`), or a resource in one step (`step 8 vale`), with
its reason. Only in an experiment run, a step skipped on purpose counts as skipped, and a check of a resource skipped
on purpose shows ⏭️ with the reason instead of running. The scripts that save to the private repo take the run from
the experiment marker in the worktree they run in, so a `run_marker` check proves the docs branch's worktree holds
the marker for the checklist's run, and that the main run's holds none.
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
sys.path.insert(0, str(REPO / "scripts/docs_pr_metrics"))
import runs  # noqa: E402

SPEC = REPO / ".claude/skills/pipeline-for-pr/evidence.yaml"
TEMPLATE = SPEC.parent / "checklist-template.md"
BASE = os.environ.get("PIPELINE_BASE_REF", "origin/v0")
DOCS_REPO = os.environ.get("DOCS_REPO", "sensible-hq/sensible-docs")

HEADER_RE = re.compile(r"^# Checklist: pipeline for sensible#(\d+)", re.M)
CHANGELOG_HEADER_RE = re.compile(r"^# Checklist: changelog ([a-z]+-\d{4})\b", re.M)
# The workflows whose checklists the checker reads: each one's header, its evidence.yaml, with checklist-template.md
# beside it, and the header value the header fills, {engine_pr} or {month}.
WORKFLOWS = [
    {"name": "pipeline-for-pr", "header": HEADER_RE, "spec": SPEC, "key": "engine_pr"},
    {"name": "changelog", "header": CHANGELOG_HEADER_RE, "spec": REPO / ".claude/skills/changelog/evidence.yaml",
     "key": "month"},
]


def workflow_for(text: str) -> dict | None:
    """The workflow whose checklist header the text carries, if any."""
    return next((w for w in WORKFLOWS if w["header"].search(text)), None)
SKIP_ITEM_RE = re.compile(r"^- ([^:]+):\s*(.*)$")
SKIP_WHAT_RE = re.compile(r"^step\s+(\d+)(?:\s+(.+))?$", re.I)
STEP_RE = re.compile(r"^- \[([ xX])\] \*\*(\d+)\.\s*(.*?)\*\*")
FIELD_RE = re.compile(r"^(\s+)- ([^:]+?):(.*)$")
PLACEHOLDER_RE = re.compile(r"<[a-z][a-z -]*>|<[^>]*once step")
# Whole-file reads in a shell command: cat, less, more, or bat at the start of a command, and the arguments up to the
# next separator or redirect. Not sed, head, or tail, which can show part of a file.
READ_CMD_RE = re.compile(r"(?:^|[;&|(]|\n)\s*(?:cat|less|more|bat)\s+([^;&|\n()<>]*)")
GLOB_CHARS = re.compile(r"[*?\[]")
READ_TOOL_LIMIT = 2000  # lines the Read tool shows when a call gives no limit
MAX_REVIEW_ROUNDS = 3  # the Gemini review's hard cap, as review.py's MAX_ROUNDS; evidence.yaml can't raise it


@dataclass
class Result:
    status: str  # pass, skipped (on purpose, in an experiment run), missing, unverified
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
    skip_reason: str = ""
    on_purpose: bool = False  # skipped on purpose, as an experiment run's control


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
                steps[-1].skip_reason = value if filled else ""
            else:
                steps[-1].fields.append((name, filled, i, value))
    return steps


def experiment_label(text: str) -> str | None:
    """The `Experiment run:` label, or None for the main run: no line, `none`, `main`, or a placeholder."""
    value = (header_value(text, "Experiment run") or "").strip("`").strip()
    if not value or value in ("none", "main"):
        return None
    if not runs.LABEL_RE.match(value):
        raise ValueError(f"`Experiment run: {value}` isn't a run label: lowercase letters, digits, and single hyphens")
    return value


def deliberate_skips(text: str) -> list[dict]:
    """The `Skipped on purpose:` list under the header: each item's step, if it names one, its resource, if it names
    one, its reason, and its line. An item with no reason doesn't count."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if re.match(r"^Skipped on purpose:", line)), None)
    if start is None:
        return []
    out = []
    for n in range(start + 1, len(lines)):
        line = lines[n]
        if STEP_RE.match(line) or not line.startswith("- "):
            break
        m = SKIP_ITEM_RE.match(line)
        if not m or not m.group(2).strip():
            continue
        what = m.group(1).strip()
        sm = SKIP_WHAT_RE.match(what)
        step, resource = (int(sm.group(1)), (sm.group(2) or "").strip().lower() or None) if sm else (None, what.lower())
        out.append({"what": what, "step": step, "resource": resource, "why": m.group(2).strip(), "line": n + 1})
    return out


def parse_checklist(path: Path) -> dict:
    text = path.read_text()
    workflow = workflow_for(text)
    if not workflow:
        raise ValueError(f"{path} isn't a pipeline-for-pr or changelog checklist")
    m = workflow["header"].search(text)
    steps = parse_text(text)
    pr = header_value(text, "Docs PR")
    ids = header_value(text, "Claude Code session ID") or ""
    experiment = experiment_label(text)
    # Skips on purpose count only in an experiment run: the main run's steps are never skipped as a control.
    skips = deliberate_skips(text) if experiment else []
    for item in skips:
        step = next((st for st in steps if st.number == item["step"]), None)
        if step and item["resource"] is None:
            step.skipped, step.on_purpose = True, True
            step.skip_reason = f"on purpose: {item['why']}"
    return {
        "path": path,
        "workflow": workflow["name"],
        "spec": workflow["spec"],
        "template": workflow["spec"].parent / "checklist-template.md",
        "engine_pr": m.group(1) if workflow["key"] == "engine_pr" else None,
        "month": m.group(1) if workflow["key"] == "month" else None,
        "docs_pr": (re.search(r"#(\d+)", pr or "") or [None, None])[1],
        "branch": (header_value(text, "Docs branch") or "").strip("`") or None,
        "session_ids": [s.strip() for s in ids.split(",") if s.strip()],
        "steps": steps,
        "experiment": experiment,
        "skips": skips,
    }


def resource_skip(checklist: dict, step: int, resource: str | None) -> dict | None:
    """The skip on purpose that covers a check of this resource in this step, if any."""
    if not resource:
        return None
    return next((s for s in checklist.get("skips", []) if s["resource"] == resource.lower()
                 and s["step"] in (None, step)), None)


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


# Commands that don't run their arguments: a `bash` check doesn't count a script named in them.
NON_EXEC = {"echo", "printf", "grep", "egrep", "fgrep", "rg", "ag"}
SHELLS = {"bash", "sh", "zsh"}
# Options whose value is prose or code, not a command to run, such as a commit message or `python3 -c`.
TEXT_FLAGS = {"-m", "--message", "-b", "--body", "-t", "--title", "--notes", "-c", "-e", "--jq", "-q"}
HEREDOC_RE = re.compile(r"<<(-?)\s*(['\"]?)([A-Za-z_][\w.-]*)\2")
SEPARATORS = set(";&|()\n")


def executed_text(command: str) -> str:
    """The parts of a shell command that run, for `bash` checks: the command with heredoc bodies and comments
    removed, quoted strings that span lines blanked, and the arguments of commands that only print or search text
    (echo, printf, grep, rg) or of options that take prose or code (-m, --body, -c) blanked. A script named in a
    README written through a heredoc, a commit message, or a grep isn't a script that ran. Single-line quoted
    arguments are kept, because paths in this repo have spaces."""
    out: list[str] = []
    words: list[str] = []  # the current simple command's words so far
    word: list[str] = []  # the current word, as written
    multiline = False  # the current word has a quoted part that spans lines
    pending: list[tuple[str, bool]] = []  # heredoc delimiters whose bodies start at the next newline
    i, n = 0, len(command)

    def finish():
        nonlocal word, multiline
        if not word:
            return
        text = "".join(word)
        head = next((w for w in words if not re.match(r"^[A-Za-z_]\w*=", w)), None)
        prev = words[-1] if words else ""
        text_flag = prev in TEXT_FLAGS or bool(re.fullmatch(r"-[A-Za-z]*[mbtceq]", prev))  # -m, or a cluster like -am
        if head is not None and head.rsplit("/", 1)[-1] in SHELLS and re.fullmatch(r"-[A-Za-z]*c", prev):
            # `bash -ic '...'` runs its argument, so the argument is scanned as a command of its own.
            inner = text[1:-1] if len(text) > 1 and text[0] == text[-1] and text[0] in "'\"" else text
            out.append(executed_text(inner))
        elif (head is not None and head.rsplit("/", 1)[-1] in NON_EXEC) or multiline or text_flag:
            out.append("…")
        elif re.match(r"^--?[\w-]+=", text) and text.split("=", 1)[0] in TEXT_FLAGS:
            out.append(text.split("=", 1)[0] + "=…")
        else:
            out.append(text)
        words.append(text)
        word, multiline = [], False

    while i < n:
        c = command[i]
        if c == "\\" and i + 1 < n:
            word.append(command[i:i + 2])
            i += 2
            continue
        if c in "'\"":
            j = i + 1
            while j < n and command[j] != c:
                j += 2 if c == '"' and command[j] == "\\" else 1
            body = command[i + 1:j]
            multiline = multiline or "\n" in body
            word.append(command[i:j + 1])
            i = j + 1
            continue
        if c == "<" and command.startswith("<<", i) and not command.startswith("<<<", i):
            m = HEREDOC_RE.match(command, i)
            if m:
                finish()
                pending.append((m.group(3), bool(m.group(1))))
                out.append(m.group(0))
                i = m.end()
                continue
        if c == "#" and not word:
            j = command.find("\n", i)
            i = n if j == -1 else j
            continue
        if c in " \t":
            finish()
            out.append(c)
            i += 1
            continue
        if c in SEPARATORS:
            finish()
            out.append(c)
            words.clear()
            i += 1
            if c == "\n" and pending:
                for delimiter, dash in pending:
                    while i < n:
                        j = command.find("\n", i)
                        j = n if j == -1 else j
                        line = command[i:j]
                        i = j + 1
                        if (line.lstrip("\t") if dash else line) == delimiter:
                            break
                pending = []
            continue
        word.append(c)
        i += 1
    finish()
    return "".join(out)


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


def template_fields(template: Path = TEMPLATE) -> dict[int, set[str]]:
    """Per step, the checklist fields the template already fills, such as the draft's path. Filling one of these
    doesn't show the step has started."""
    try:
        lines = template.read_text().splitlines()
    except OSError:
        return {}
    out, step = {}, None
    for line in lines:
        if sm := STEP_RE.match(line):
            step = out.setdefault(int(sm.group(2)), set())
        elif (fm := FIELD_RE.match(line)) and step is not None and fm.group(3).strip():
            step.add(fm.group(2).strip())
    return out


def started(step: Step, spec: dict, window: Window | None, template: Path = TEMPLATE) -> bool:
    """Has the step started? It has when it's ticked, when its window opened, when it has no skill file to read, or
    when a checklist field the template leaves empty has been filled."""
    checks = spec.get(step.number, [])
    if step.ticked or (window and window.hit) or not any(opens_window(c) for c in checks):
        return True
    prefilled = template_fields(template).get(step.number, set())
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
    return re.sub(r"\{(engine_pr|docs_pr|branch|month)\}", sub, template)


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
    """Fill a path template: {engine_pr}, {docs_pr}, {branch}, and {month} from the header, and {field:Name} with each path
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
    label = c.get("label") or (f"Read `{c['path']}`" if c.get("path") else kind)
    skip = resource_skip(checklist, ctx["step"].number, c.get("resource")) if ctx.get("step") else None
    if skip:
        return Result("skipped", label, f"{c['resource']} skipped on purpose: {skip['why']}",
                      f"{checklist['path']}:{skip['line']}")
    if checklist.get("experiment") and c.get("experiment_skip"):
        return Result("skipped", label, f"experiment run: {c['experiment_skip']}")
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
            hit = next((e for e in events if e.kind == "bash" and pattern.search(executed_text(e.value))), None)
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
            pattern = re.compile(fill(c["contains"], checklist, regex=True)) if "contains" in c else None
            # lacks: a pattern no line may match. every: each line matching `lines` must also match `match`, such
            # as each release-note bullet carrying its disposition.
            lacks = re.compile(c["lacks"]) if "lacks" in c else None
            every = c.get("every")
            found = []
            for path in expand(c["path"], checklist):
                matches = next((m for r in roots if (m := sorted(glob.glob(str(r / path))))), [])
                if not matches:
                    return Result("missing", c["label"], f"no file matching `{path}`")
                for m in matches:
                    lines = Path(m).read_text(errors="replace").splitlines()
                    if lacks and (n := next((n for n, l in enumerate(lines, 1) if lacks.search(l)), None)):
                        return Result("missing", c["label"], f"a line matches `{c['lacks']}`", f"{m}:{n}")
                    if every:
                        wanted = [(n, l) for n, l in enumerate(lines, 1) if re.search(every["lines"], l)]
                        bad = [n for n, l in wanted if not re.search(every["match"], l)]
                        if not wanted:
                            return Result("missing", c["label"], f"no line matching `{every['lines']}`", f"{m}:1")
                        if bad:
                            return Result("missing", c["label"], f"{len(bad)} of {len(wanted)} line(s) don't match "
                                          f"`{every['match']}`", f"{m}:{bad[0]}")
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

        if kind == "review_rounds":
            return review_rounds(c, ctx)

        if kind == "regrades":
            return regrades(c, ctx, events)

        if kind == "run_marker":
            return run_marker(c, ctx)

        if kind == "gate":
            # A later step can't proceed until the gated step's evidence all passes. The Stop hook blocks a reply
            # while a started step's gate fails; see design.md.
            target = next((s for s in checklist["steps"] if s.number == c["step"]), None)
            label = c.get("label") or f"Step {c['step']}'s evidence all passes"
            if target is None:
                return Result("missing", label, f"no step {c['step']} on the checklist")
            if target.skipped:
                detail = f"skipped {target.skip_reason}" if target.on_purpose else f"skipped: {target.skip_reason}"
                return Result("skipped" if target.on_purpose else "pass", label, detail,
                              f"{checklist['path']}:{target.line}")
            base = {k: ctx[k] for k in ("spec", "checklist", "events", "main", "roots", "worktree")}
            outcome = outcome_for(base, target)
            failing = [r.label for r in outcome["results"] if r.status not in PASSING]
            if not outcome["started"]:
                return Result("missing", label, f"step {c['step']} hasn't started", f"{checklist['path']}:{target.line}")
            if failing:
                return Result("missing", label, f"step {c['step']} is blocking: " + "; ".join(failing),
                              f"{checklist['path']}:{target.line}")
            return Result("pass", label, f"{len(outcome['results'])} check(s)", f"{checklist['path']}:{target.line}")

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


def run_marker(c: dict, ctx: dict) -> Result:
    """The scripts that save take the run from the marker in the worktree they run in, so the docs branch's worktree
    must hold the marker for the checklist's `Experiment run:` label, with the same docs PR and skips on purpose, and
    the main run's worktree must hold none."""
    checklist, worktree = ctx["checklist"], ctx.get("worktree")
    want = checklist.get("experiment")
    label = c.get("label") or "The worktree's experiment marker matches the checklist's run"
    if worktree is None:
        if want:
            return Result("missing", label, f"the experiment branch `{checklist['branch']}` has no worktree to hold "
                                            "its marker")
        return Result("pass", label, "the main run, and the docs branch has no worktree to hold a marker")
    path = worktree / runs.MARKER
    if not path.exists():
        if want:
            return Result("missing", label, f"no marker at `{path}`, so the scripts would save to the main run; the "
                                            "experiment-run skill commits it")
        return Result("pass", label, "the main run, and its worktree has no marker", str(worktree))
    try:
        marker = runs.read_marker(worktree)
    except runs.RunError as e:
        return Result("missing", label, str(e), str(path))
    if not want:
        return Result("missing", label, f"the checklist is the main run's, but `{path}` marks run "
                                        f"`{marker['label']}`, so the scripts would save to that run", str(path))
    problems = []
    if marker["label"] != want:
        problems.append(f"the marker says run `{marker['label']}`, the checklist `{want}`")
    if checklist.get("docs_pr") and str(marker["docs_pr"]) != checklist["docs_pr"]:
        problems.append(f"the marker's docs PR is #{marker['docs_pr']}, the checklist's #{checklist['docs_pr']}")
    ours = sorted(s.split(":", 1)[0].strip().lower() for s in marker.get("skipped", []))
    theirs = sorted(s["what"].lower() for s in checklist.get("skips", []))
    if ours != theirs:
        problems.append(f"the marker skips {', '.join(ours) or 'nothing'}, the checklist {', '.join(theirs) or 'nothing'}")
    if problems:
        return Result("missing", label, "; ".join(problems), str(path))
    return Result("pass", label, f"the marker names run `{want}`", str(path))


REVIEW_ID_RE = re.compile(r"^### (round-\d+-[a-z0-9-]+)\s*$", re.M)


def review_unanswered(feedback: str, response: str) -> list[str]:
    """The feedback ids a Gemini review response doesn't answer: each needs a `### <id>` section that says
    `Changed:` with a commit hash, or `Disagree:` with a reason. scripts/gemini_review/review.py applies the same
    rule before it runs the next round."""
    sections = {m.group(1): m for m in REVIEW_ID_RE.finditer(response)}
    missing = []
    for fid in REVIEW_ID_RE.findall(feedback):
        m = sections.get(fid)
        nxt = re.compile(r"^#{1,3} ", re.M).search(response, m.end()) if m else None
        body = response[m.end(): nxt.start() if nxt else len(response)] if m else ""
        if not (re.search(r"^Changed:.*\b[0-9a-f]{7,40}\b", body, re.M) or re.search(r"^Disagree:\s*\S", body, re.M)):
            missing.append(fid)
    return missing


def round_files(folder: Path) -> dict[int, str]:
    """The Gemini review's feedback files in the checklist's folder, by round."""
    return {int(m.group(1)): f.read_text() for f in folder.glob("gemini-review-round-*.md")
            if (m := re.fullmatch(r"gemini-review-round-(\d+)\.md", f.name))}


def round_header(text: str, name: str) -> str | None:
    m = re.search(rf"^{re.escape(name)}:\s*(\S+)", text, re.M)
    return m.group(1) if m else None


def review_rounds(c: dict, ctx: dict) -> Result:
    """The Gemini review's rounds, from the files review.py and Claude leave in the checklist's folder: each round's
    feedback file, a response answering every id of each failed round before the last allowed one, a docs commit
    between a failed round and the next, and an end: the last round passed, or the last allowed round failed."""
    checklist, label = ctx["checklist"], c.get("label") or "Gemini review rounds"
    folder = checklist["path"].parent
    limit = MAX_REVIEW_ROUNDS
    texts = round_files(folder)
    rounds = sorted(texts)
    if not rounds:
        return Result("missing", label, f"no `gemini-review-round-<k>.md` in `{folder.name}/`")
    if rounds != list(range(1, len(rounds) + 1)):
        return Result("missing", label, f"rounds aren't numbered 1 to {len(rounds)}: {rounds}")
    problems = []
    results = {k: round_header(t, "Result") for k, t in texts.items()}
    commits = {k: round_header(t, "Reviewed commit") or "" for k, t in texts.items()}
    worktree = ctx.get("worktree")
    for k in rounds:
        if results[k] not in ("pass", "fail"):
            problems.append(f"round {k} has no `Result: pass` or `Result: fail` line")
            continue
        if results[k] == "pass":
            if k != rounds[-1]:
                problems.append(f"round {k} passed, but round {k + 1} ran after it")
            continue
        if k >= limit:
            continue  # the last allowed round: Frances sees its items after she grades, and nothing is revised
        response = folder / f"gemini-review-round-{k}-response.md"
        if not response.is_file():
            problems.append(f"round {k} failed and has no `{response.name}`")
        elif missing := review_unanswered(texts[k], response.read_text()):
            problems.append(f"`{response.name}` doesn't answer " + ", ".join(missing))
        if k + 1 in texts:
            if worktree is None:
                problems.append("the docs branch has no worktree to check the revision commits in")
            elif not git("log", "--format=%h", f"{commits[k]}..{commits[k + 1]}", "--", "docs/",
                         cwd=worktree).stdout.strip():
                problems.append(f"no docs commit between round {k} ({commits[k] or 'no commit'}) "
                                f"and round {k + 1} ({commits[k + 1] or 'no commit'})")
    last = rounds[-1]
    if len(rounds) > limit:
        problems.append(f"{len(rounds)} rounds ran; the limit is {limit}")
    if results[last] == "fail" and last < limit:
        problems.append(f"round {last} failed; revise, grade the revision, and run round {last + 1}")
    link = f"{folder / f'gemini-review-round-{last}.md'}:1"
    if problems:
        return Result("missing", label, "; ".join(problems), link)
    # Says how the review ended without pass or fail, which Frances shouldn't see before she grades.
    return Result("pass", label, f"{len(rounds)} round(s), and the review ended", link)


def regrades(c: dict, ctx: dict, events: list) -> Result:
    """Claude's grade of each revision, saved before the next round: for each round k that has a round k + 1, a
    `draft_grade.py claude <docs-pr> ... --iteration k` command that ran between round k's review and round k + 1's.
    review.py refuses round k + 1 without iteration k in the record; this check reads the transcript, because the
    record is in the private repo. The command isn't shown, because it carries the grades."""
    checklist, label = ctx["checklist"], c.get("label") or "Claude graded each revision"
    texts = round_files(checklist["path"].parent)
    if not texts:
        return Result("missing", label, "no Gemini review round has run")
    rounds, missing, links = sorted(texts), [], []
    for k in rounds[:-1]:
        pattern = re.compile(fill(c["pattern"], checklist, regex=True).replace("{iteration}", str(k)))
        lo, hi = (parse_ts(round_header(texts[n], "Reviewed at") or "") for n in (k, k + 1))
        hit = next((e for e in events if e.kind == "bash" and pattern.search(executed_text(e.value))
                    and in_window(e.ts, lo, hi)), None)
        if hit:
            links.append(hit.link)
        else:
            missing.append(f"iteration {k}, between round {k} and round {k + 1}")
    if missing:
        return Result("missing", label, "no grade saved for " + "; ".join(missing))
    if not links:
        return Result("pass", label, "one round, so no revision to grade")
    return Result("pass", label, f"{len(links)} iteration(s), command not shown", links[-1])


def prepare(checklist_path: Path, transcript: Path | None) -> dict:
    """Everything the checks of any step need: the spec, the checklist, the transcript events, and the windows."""
    checklist = parse_checklist(checklist_path)
    spec = {int(k): v for k, v in yaml.safe_load(checklist["spec"].read_text()).items()}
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
    if step.on_purpose:
        return {**head, "started": True, "results": [Result("skipped", "Step skipped on purpose", step.skip_reason,
                                                            f"{base['checklist']['path']}:{step.line}")]}
    if not started(step, spec, window, base["checklist"]["template"]):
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


ICON = {"pass": "✅", "skipped": "⏭️", "missing": "❌", "unverified": "⚠️"}
PASSING = {"pass", "skipped"}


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
    return 0 if all(r.status in PASSING for r in outcome["results"]) else 1


if __name__ == "__main__":
    sys.exit(main())
