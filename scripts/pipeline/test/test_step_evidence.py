"""Tests for scripts/pipeline/step_evidence.py and the Stop hook .claude/hooks/pipeline_evidence_gate.py.

Each test builds a throwaway git repo with a pipeline checklist and a fake session transcript, then runs the
script or the hook the way Claude Code does. `gh` is replaced by a stub on PATH.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts/pipeline/step_evidence.py"
HOOK = REPO / ".claude/hooks/pipeline_evidence_gate.py"
SESSION = "11111111-2222-3333-4444-555555555555"
TEMPLATE = (REPO / ".claude/skills/pipeline-for-pr/checklist-template.md").read_text()
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def git(repo, *args, env=None):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV, **(env or {})}).stdout


class World:
    def __init__(self, tmp: Path):
        self.repo = tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "v0")
        (self.repo / "README.md").write_text("base\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "base")
        git(self.repo, "branch", "base-ref")
        self.checklist = self.repo / ".claude/sessions/run/checklist.md"
        self.checklist.parent.mkdir(parents=True)
        self.transcript = tmp / "projects" / f"{SESSION}.jsonl"
        self.transcript.parent.mkdir()
        self.records: list[dict] = []
        self.bin = tmp / "bin"
        self.bin.mkdir()
        self.gh_body("")
        self.write_checklist()

    def write_checklist(self, ticked=(), fields=None, header=None):
        text = TEMPLATE.replace("<engine-pr>", "4321").replace("<session-id>", SESSION)
        text = text.replace("<session-name>", "run")
        for k, v in (header or {}).items():
            text = text.replace(f"{k}: <", f"{k}: {v} <!--", 1).replace(f"{k}: {v} <!--", f"{k}: {v}\n<!--", 1)
            text = "\n".join(l for l in text.splitlines() if not l.startswith("<!--"))
        for n in ticked:
            text = text.replace(f"- [ ] **{n}.", f"- [x] **{n}.")
        for name, value in (fields or {}).items():
            text = text.replace(f"  - {name}:", f"  - {name}: {value}", 1)
        self.checklist.write_text(text)

    def say(self, ts: str, *items):
        content = []
        for kind, value in items:
            if kind == "text":
                content.append({"type": "text", "text": value})
            else:
                key = {"Read": "file_path", "Bash": "command", "Skill": "skill"}[kind]
                content.append({"type": "tool_use", "name": kind, "input": {key: value}})
        self.records.append({"type": "assistant", "timestamp": ts, "message": {"content": content}})
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in self.records))

    def tool(self, ts: str, name: str, **inp):
        self.records.append({"type": "assistant", "timestamp": ts, "message": {"content": [
            {"type": "tool_use", "id": f"toolu_{len(self.records)}", "name": name, "input": inp}]}})
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in self.records))

    def gh_body(self, body: str):
        gh = self.bin / "gh"
        gh.write_text("#!/bin/sh\ncat <<'EOF'\n" + json.dumps({"body": body, "url": "https://example/pr/9"}) + "\nEOF\n")
        gh.chmod(0o755)

    def env(self):
        return {**os.environ, **GIT_ENV, "PATH": f"{self.bin}:{os.environ['PATH']}", "PIPELINE_BASE_REF": "base-ref"}

    def script(self, *extra):
        out = subprocess.run([sys.executable, str(SCRIPT), "--checklist", str(self.checklist), "--transcript",
                              str(self.transcript), "--json", *extra], capture_output=True, text=True, env=self.env())
        return out.returncode, json.loads(out.stdout) if out.stdout.startswith("{") else out.stdout

    def hook(self, **event):
        payload = {"session_id": SESSION, "transcript_path": str(self.transcript), "cwd": str(self.repo), **event}
        out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                             env=self.env())
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout) if out.stdout.strip() else None


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def statuses(outcome):
    return [(r["label"], r["status"]) for r in outcome["results"]]


UPDATE_DOCS_READ = "Read `.claude/skills/update-docs-from-pr/SKILL.md`"


BRIEF = ".claude/briefs/brief-a.md"
STEP1_FIELDS = {"Merged into the engine's default branch, or still in an open PR": "merged",
                "Affected pages": "`docs/a.md`", "Existing docs PR, if any": "none", "Extractor directories": "none"}


def write_brief(world, text="# User brief: A\n\n## Research\n\n### Related engine PRs\n\nNone.\n"):
    path = world.repo / BRIEF
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path
NOTION = "mcp__claude_ai_Notion__notion-search"
SLACK = "mcp__claude_ai_Slack__slack_search_public_and_private"


def research(world, day="2026-11-24"):
    """A full step 1: research-feature's reads and searches, then update-docs-from-pr's, and the Gemini login check."""
    world.say(f"{day}T10:00:00Z", ("Read", "/x/repo/.claude/skills/research-feature/SKILL.md"))
    world.say(f"{day}T10:01:00Z", ("Bash", "gh pr view 4321 --repo sensible-hq/sensible --json state"))
    world.say(f"{day}T10:02:00Z", ("Bash", 'gh search code "page_range" --repo "$APP_REPO"'))
    world.tool(f"{day}T10:03:00Z", NOTION, query="page range")
    world.tool(f"{day}T10:04:00Z", NOTION, query="unmatched pages dropped")
    world.tool(f"{day}T10:05:00Z", SLACK, query="page range")
    world.tool(f"{day}T10:06:00Z", SLACK, query="pages dropped from portfolio")
    world.say(f"{day}T10:07:00Z", ("Bash", 'gh search issues "page range" --repo sensible-hq/sensible'))
    world.say(f"{day}T10:07:30Z", ("Bash", 'gh pr list --repo "$ENGINE_REPO" --state open --json number,title,files'))
    world.say(f"{day}T10:08:00Z", ("Read", "/x/repo/.claude/skills/update-docs-from-pr/SKILL.md"))
    world.say(f"{day}T10:09:00Z", ("Bash", 'gh pr list --repo x --state all --search "sensible#4321"'))
    world.say(f"{day}T10:09:30Z", ("Bash", "scripts/gemini_review/login.sh check"))


def test_step1_passes_with_links_to_the_transcript(world):
    research(world)
    brief = write_brief(world)
    world.write_checklist(fields=STEP1_FIELDS)
    world.checklist.write_text(world.checklist.read_text().replace("`.claude/briefs/brief-<slug>.md`", f"`{BRIEF}`"))
    code, out = world.script()
    assert code == 0, out
    assert out["step"] == 1
    t = world.transcript
    assert [r["link"] for r in out["results"]][:12] == [f"{t}:{n}" for n in (1, 12, 10, 2, 3, 4, 6, 8, 9, 11)] + [
        f"{brief}:3", f"{brief}:5"]


def test_step1_needs_both_skill_files_read(world):
    research(world)
    world.records = [r for r in world.records if "research-feature" not in json.dumps(r)]
    world.say("2026-11-24T10:10:00Z", ("text", "done"))
    _, out = world.script()
    result = dict(statuses(out))
    assert result["Read `.claude/skills/research-feature/SKILL.md`"] == "missing"
    assert result["Read `.claude/skills/update-docs-from-pr/SKILL.md`"] == "pass"


# --- tool checks ---------------------------------------------------------------------------------------------

def test_tool_check_passes_with_two_distinct_searches(world):
    research(world)
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}
    assert result["Searched Notion"]["status"] == "pass"
    assert result["Searched Notion"]["detail"] == "2 distinct call(s)"
    assert result["Searched Slack"]["link"] == f"{world.transcript}:6"


def test_tool_check_fails_without_the_tool(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.tool("2026-11-24T10:01:00Z", "mcp__claude_ai_Notion__notion-search-agents", query="page range")
    world.tool("2026-11-24T10:02:00Z", "mcp__claude_ai_Notion__notion-fetch", id="abc")
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}
    assert result["Searched Notion"]["status"] == "missing"  # a longer tool name or a fetch isn't a search
    assert result["Searched Notion"]["detail"].startswith("0 of 2")
    assert result["Searched Slack"]["status"] == "missing"


def test_tool_check_below_the_minimum_count(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.tool("2026-11-24T10:01:00Z", NOTION, query="page range")
    world.tool("2026-11-24T10:02:00Z", NOTION, query="page range")  # the same search again isn't a new phrasing
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}
    assert result["Searched Notion"]["status"] == "missing"
    assert result["Searched Notion"]["detail"].startswith("1 of 2")
    assert result["Searched Notion"]["link"] == f"{world.transcript}:2"


def test_tool_calls_before_the_step_window_dont_count(world):
    world.tool("2026-11-24T09:00:00Z", NOTION, query="page range")
    world.tool("2026-11-24T09:01:00Z", NOTION, query="unmatched pages")
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.tool("2026-11-24T10:01:00Z", NOTION, query="page range")
    _, out = world.script()
    assert dict(statuses(out))["Searched Notion"] == "missing"


def test_tool_check_input_pattern_and_placeholders(world, monkeypatch):
    sys.path.insert(0, str(SCRIPT.parent))
    import step_evidence as se
    world.tool("2026-11-24T10:00:00Z", SLACK, query="sensible#4321 page range")
    world.tool("2026-11-24T10:01:00Z", SLACK, query="page range")
    events = se.load_events([world.transcript])
    assert [(e.kind, e.value) for e in events] == [("tool", SLACK), ("tool", SLACK)]
    ctx = {"checklist": {"engine_pr": "4321"}, "events": events, "start": None}
    c = {"kind": "tool", "label": "L", "name": SLACK, "input": "sensible#{engine_pr}"}
    assert se.check({**c, "min": 1}, ctx).status == "pass"
    assert se.check({**c, "min": 2}, ctx).status == "missing"


def test_missing_evidence_is_reported_with_the_empty_checklist_field(world):
    world.say("2026-11-24T09:59:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.say("2026-11-24T10:00:00Z", ("Bash", "gh pr view 9999"))
    code, out = world.script()
    assert code == 1
    result = dict(statuses(out))
    assert result["Read `.claude/skills/update-docs-from-pr/SKILL.md`"] == "missing"
    assert result["Fetched the engine PR's state"] == "missing"  # a different PR number doesn't count
    checklist = out["results"][-1]
    assert "Affected pages" in checklist["detail"]
    assert checklist["link"].startswith(f"{world.checklist}:")


def test_a_reread_is_needed_for_a_later_step_using_the_same_skill(world):
    # Step 5 follows update-docs-from-pr like step 1 does; step 1's read must not satisfy step 5.
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/update-docs-from-pr/SKILL.md"))
    world.say("2026-11-24T10:10:00Z", ("Skill", "upload-pr-extractor"))
    world.say("2026-11-24T10:20:00Z", ("Bash", "cat .claude/skills/json5-commenter/SKILL.md"))
    world.say("2026-11-24T10:30:00Z", ("Read", "/r/.claude/skills/create-docs-example/SKILL.md"))
    world.write_checklist(ticked=(1, 2, 3, 4))
    code, out = world.script()
    assert (code, out["step"], out["started"]) == (0, 5, False)  # step 1's read doesn't start step 5
    world.say("2026-11-24T10:40:00Z", ("Read", "/r/.claude/skills/update-docs-from-pr/SKILL.md"))
    _, out = world.script()
    assert out["results"][0]["status"] == "pass"
    assert out["results"][0]["link"] == f"{world.transcript}:5"


@pytest.mark.parametrize("kind,value,counts", [
    ("Read", "/r/.claude/skills/update-docs-from-pr/SKILL.md", True),
    ("Bash", "cat .claude/skills/update-docs-from-pr/SKILL.md", True),
    ("Bash", "cat -n /r/.claude/skills/update-docs-from-pr/SKILL.md | less", True),
    ("Skill", "update-docs-from-pr", True),
    ("Bash", "sed -n 100,125p .claude/skills/update-docs-from-pr/SKILL.md", False),
    ("Bash", "grep -n Step .claude/skills/update-docs-from-pr/SKILL.md; cat notes.txt", False),
    ("Read", "/r/.claude/skills/update-docs-from-pr/SKILL.md.bak", False),
    ("Bash", "python3 - <<'X'\nrun('cat .claude/skills/update-docs-from-pr/SKILL.md')\nX", False),
    ("Bash", "cd /r && cat .claude/skills/update-docs-from-pr/SKILL.md", True),
])
def test_only_a_whole_file_read_of_the_skill_counts(world, kind, value, counts):
    world.say("2026-11-24T09:59:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.say("2026-11-24T10:00:00Z", (kind, value))
    _, out = world.script()
    assert (dict(statuses(out))[UPDATE_DOCS_READ] == "pass") is counts


def partial_read(world, ts, path, **span):
    world.records.append({"type": "assistant", "timestamp": ts, "message": {"content": [
        {"type": "tool_use", "name": "Read", "input": {"file_path": path, **span}}]}})
    world.transcript.write_text("".join(json.dumps(r) + "\n" for r in world.records))


UPDATE_DOCS = "/r/.claude/skills/update-docs-from-pr/SKILL.md"
UPDATE_DOCS_LINES = len((REPO / ".claude/skills/update-docs-from-pr/SKILL.md").read_text().splitlines())


def test_a_partial_read_tool_call_doesnt_count(world):
    world.say("2026-11-24T09:59:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    partial_read(world, "2026-11-24T10:00:00Z", UPDATE_DOCS, offset=100, limit=20)
    _, out = world.script()
    assert dict(statuses(out))[UPDATE_DOCS_READ] == "missing"


def test_partial_reads_that_cover_every_line_count_as_a_full_read(world):
    # The sensible#3557 run read update-docs-from-pr from line 80 to the end, then its first 79 lines.
    world.say("2026-11-24T09:59:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    partial_read(world, "2026-11-24T10:00:00Z", UPDATE_DOCS, offset=80)
    _, out = world.script()
    assert dict(statuses(out))[UPDATE_DOCS_READ] == "missing"
    partial_read(world, "2026-11-24T10:01:00Z", UPDATE_DOCS, limit=79)
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}[UPDATE_DOCS_READ]
    assert result["status"] == "pass"
    assert result["link"] == f"{world.transcript}:3"  # the read that completed the file


def test_partial_reads_with_a_gap_dont_count(world):
    world.say("2026-11-24T09:59:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    partial_read(world, "2026-11-24T10:00:00Z", UPDATE_DOCS, offset=81)
    partial_read(world, "2026-11-24T10:01:00Z", UPDATE_DOCS, limit=79)  # line 80 is never read
    _, out = world.script()
    assert dict(statuses(out))[UPDATE_DOCS_READ] == "missing"
    partial_read(world, "2026-11-24T10:02:00Z", UPDATE_DOCS, offset=80, limit=1)
    _, out = world.script()
    assert dict(statuses(out))[UPDATE_DOCS_READ] == "pass"


def test_partial_reads_open_a_steps_window(world):
    # Step 5's read in parts opens its window, so step 1's earlier read doesn't stand in for it.
    world.say("2026-11-24T10:00:00Z", ("Read", UPDATE_DOCS))
    for n, skill in enumerate(["upload-pr-extractor", "json5-commenter", "create-docs-example"], 1):
        world.say(f"2026-11-24T10:0{n}:00Z", ("Read", f"/r/.claude/skills/{skill}/SKILL.md"))
    partial_read(world, "2026-11-24T10:05:00Z", UPDATE_DOCS, offset=80)
    partial_read(world, "2026-11-24T10:06:00Z", UPDATE_DOCS, limit=79)
    world.write_checklist(ticked=(1, 2, 3, 4))
    _, out = world.script()
    assert out["started"] is True
    assert out["results"][0]["link"] == f"{world.transcript}:6"
    assert UPDATE_DOCS_LINES > 79


def test_transcripts_are_found_by_session_id_without_a_path(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/update-docs-from-pr/SKILL.md"))
    out = subprocess.run([sys.executable, str(SCRIPT), "--checklist", str(world.checklist), "--json"],
                         capture_output=True, text=True,
                         env={**world.env(), "CLAUDE_PROJECTS_DIR": str(world.transcript.parent.parent)})
    assert dict(statuses(json.loads(out.stdout)))[UPDATE_DOCS_READ] == "pass"


def test_a_skipped_step_moves_the_current_step_on(world):
    world.write_checklist(ticked=(1,))
    world.checklist.write_text(world.checklist.read_text().replace(
        "  - Sensible app URLs:", "  - Skipped: the PR has no extractor\n  - Sensible app URLs:"))
    _, out = world.script()
    assert out["step"] == 3


def test_file_check_links_the_matching_line(world):
    draft = world.repo / "drafts/4321-example.md"
    draft.parent.mkdir()
    draft.write_text("# Example\n\n```json\n{\n  // the anchor\n}\n```\n")
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/json5-commenter/SKILL.md"))
    world.write_checklist(ticked=(1, 2))
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}
    assert result["Example draft has a JSON block"]["link"] == f"{draft}:3"
    assert result["Example draft has comments"]["link"] == f"{draft}:5"
    draft.write_text("# Example\n\n```json\n{\n  \"id\": \"x\", /* json5-commenter's style */\n}\n```\n")
    _, out = world.script()
    assert {r["label"]: r for r in out["results"]}["Example draft has comments"]["link"] == f"{draft}:5"


def test_docs_pr_checks_are_unverified_before_step_4_fills_the_header(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/create-docs-example/SKILL.md"))
    world.write_checklist(ticked=(1, 2, 3))
    _, out = world.script()
    result = dict(statuses(out))
    assert result["Committed a docs change on the docs branch"] == "unverified"
    assert result["Docs PR body lists the engine PR"] == "unverified"


def test_commit_and_pr_body_checks(world):
    world.say("2026-01-01T00:00:00Z", ("Read", "/r/.claude/skills/create-docs-example/SKILL.md"))
    git(world.repo, "checkout", "-qb", "feature")
    (world.repo / "docs").mkdir()
    (world.repo / "docs/page.md").write_text("page\n")
    git(world.repo, "add", "docs")
    git(world.repo, "commit", "-qm", "Add the example page")
    world.gh_body("Docs for sensible-hq/sensible#4321.")
    world.write_checklist(ticked=(1, 2, 3), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}
    assert result["Committed a docs change on the docs branch"]["status"] == "pass"
    assert "Add the example page" in result["Committed a docs change on the docs branch"]["detail"]
    assert result["Docs PR body lists the engine PR"]["status"] == "pass"
    world.gh_body("Docs for sensible-hq/sensible#43210.")
    _, out = world.script()
    assert dict(statuses(out))["Docs PR body lists the engine PR"] == "missing"


def test_commits_from_before_the_step_started_dont_count(world):
    git(world.repo, "checkout", "-qb", "feature")
    (world.repo / "docs").mkdir()
    (world.repo / "docs/page.md").write_text("page\n")
    git(world.repo, "add", "docs")
    git(world.repo, "commit", "-qm", "Example page", env={"GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"})
    world.say("2026-01-02T00:00:00Z", ("Read", "/r/.claude/skills/create-docs-example/SKILL.md"))
    world.write_checklist(ticked=(1, 2, 3), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})
    _, out = world.script()
    assert dict(statuses(out))["Committed a docs change on the docs branch"] == "missing"


# --- windows ------------------------------------------------------------------------------------------------

def test_a_steps_window_closes_when_the_next_step_starts(world):
    # Research done during step 2 doesn't count for step 1, as research during step 5 once did.
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.say("2026-11-24T10:01:00Z", ("Read", UPDATE_DOCS))
    world.say("2026-11-24T10:02:00Z", ("Read", "/r/.claude/skills/upload-pr-extractor/SKILL.md"))
    world.say("2026-11-24T10:03:00Z", ("Bash", "gh pr view 4321 --repo sensible-hq/sensible"))
    world.write_checklist(ticked=(1,))
    _, out = world.script("--step", "1")
    assert dict(statuses(out))["Fetched the engine PR's state"] == "missing"
    world.say("2026-11-24T10:01:30Z", ("Bash", "gh pr view 4321 --repo sensible-hq/sensible"))
    world.records.sort(key=lambda r: r["timestamp"])
    world.say("2026-11-24T10:04:00Z", ("text", "ok"))
    _, out = world.script("--step", "1")
    assert dict(statuses(out))["Fetched the engine PR's state"] == "pass"


def test_later_steps_dont_close_the_current_steps_window(world):
    # Step 1 reads update-docs-from-pr, which step 5 also reads; that read mustn't open step 5 and end step 1.
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.say("2026-11-24T10:01:00Z", ("Read", UPDATE_DOCS))
    world.say("2026-11-24T10:02:00Z", ("Bash", "gh pr view 4321 --repo sensible-hq/sensible"))
    _, out = world.script()
    assert dict(statuses(out))["Fetched the engine PR's state"] == "pass"


def docs_commit(world, name, when):
    (world.repo / "docs").mkdir(exist_ok=True)
    (world.repo / f"docs/{name}.md").write_text(name + "\n")
    git(world.repo, "add", "docs")
    git(world.repo, "commit", "-qm", f"Add {name}", env={"GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when})


def test_a_commit_counts_only_for_the_step_whose_window_it_falls_in(world):
    # A step 4 commit was once credited to step 5 because step 5's window had no start of its own.
    world.say("2026-11-24T09:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/create-docs-example/SKILL.md"))
    world.say("2026-11-24T11:00:00Z", ("Read", UPDATE_DOCS))
    world.say("2026-11-24T13:00:00Z", ("Read", "/r/.claude/skills/grade-draft/SKILL.md"))
    git(world.repo, "checkout", "-qb", "feature")
    docs_commit(world, "example", "2026-11-24T10:30:00Z")
    world.write_checklist(ticked=(1, 2, 3, 4, 5), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})
    label = "Committed the docs draft"
    _, out = world.script("--step", "5")
    assert dict(statuses(out))[label] == "missing"
    _, out = world.script("--step", "4")
    assert "Add example" in {r["label"]: r for r in out["results"]}["Committed a docs change on the docs branch"]["detail"]
    docs_commit(world, "late", "2026-11-24T14:00:00Z")  # after step 6 started: not step 5's either
    _, out = world.script("--step", "5")
    assert dict(statuses(out))[label] == "missing"
    docs_commit(world, "draft", "2026-11-24T12:00:00Z")
    _, out = world.script("--step", "5")
    assert "Add draft" in {r["label"]: r for r in out["results"]}[label]["detail"]


# --- style pass ---------------------------------------------------------------------------------------------

STYLE_GUIDES = "Read every style guide in `.claude/style-guide/`"
PREFERENCES = "Read `.claude/preferences/editorial-preferences.md`"
REVISE = "Read `.claude/skills/revise-doc-style/SKILL.md`"
STYLE_PASS = "/r/.claude/skills/pipeline-for-pr/style-pass.md"


def at_step_8(world, **experiment_args):
    """The Gemini review done and ticked, and step 8 opened by its read of style-pass.md."""
    finish_step_7(world)
    tick(world, 7)
    if experiment_args:
        experiment(world, **experiment_args)
    world.say("2026-11-24T12:30:00Z", ("Read", STYLE_PASS))


def test_the_drafting_steps_carry_no_style_checks(world):
    # Steps 4 and 5 write content only: the style pass, Vale, and the Jev judge are step 8's.
    import yaml
    spec = yaml.safe_load((REPO / ".claude/skills/pipeline-for-pr/evidence.yaml").read_text())
    for n in (4, 5, 7):
        assert not [c for c in spec[n] if c.get("resource") in ("full style pass", "vale", "jev judge")], n
    assert {c["resource"] for c in spec[8] if c.get("resource")} == {"full style pass", "vale", "jev judge"}


def test_the_style_pass_needs_every_style_guide_read(world):
    at_step_8(world)
    guides = sorted(p.name for p in (REPO / ".claude/style-guide").glob("*.md"))
    for i, name in enumerate(guides[:-1]):
        world.say(f"2026-11-24T12:31:{i:02d}Z", ("Read", f"/r/.claude/style-guide/{name}"))
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}
    assert out["step"] == 8
    assert result[STYLE_GUIDES]["status"] == "missing"
    assert result[STYLE_GUIDES]["detail"] == f"1 of {len(guides)} not read in full: {guides[-1]}"
    assert result[PREFERENCES]["status"] == result[REVISE]["status"] == "missing"
    world.say("2026-11-24T12:32:00Z", ("Bash", f"cat /r/.claude/style-guide/{guides[-1]} "
                                               "/r/.claude/preferences/editorial-preferences.md"))
    finished = len(world.records)
    world.say("2026-11-24T12:33:00Z", ("Skill", "revise-doc-style"))
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}
    assert [result[k]["status"] for k in (STYLE_GUIDES, PREFERENCES, REVISE)] == ["pass"] * 3
    assert result[STYLE_GUIDES]["link"] == f"{world.transcript}:{finished}"  # the read that finished them


def test_a_shell_glob_reads_every_style_guide(world):
    at_step_8(world)
    world.say("2026-11-24T12:31:00Z", ("Bash", 'cd "$DOCS_DIR" && cat .claude/style-guide/*.md'))
    _, out = world.script()
    assert dict(statuses(out))[STYLE_GUIDES] == "pass"


def test_style_guides_read_before_the_step_dont_count(world):
    world.say("2026-11-24T09:00:00Z", ("Bash", "cat .claude/style-guide/*.md .claude/preferences/editorial-preferences.md"))
    at_step_8(world)
    _, out = world.script()
    assert dict(statuses(out))[STYLE_GUIDES] == dict(statuses(out))[PREFERENCES] == "missing"


def style_the_draft(world, iteration=1, run=""):
    """A full step 8 after at_step_8: the reads, Vale, the judge, the style commit, the final grade, the fields."""
    world.say("2026-11-24T12:31:00Z", ("Bash", "cat .claude/style-guide/*.md .claude/preferences/editorial-preferences.md"))
    world.say("2026-11-24T12:32:00Z", ("Read", "/r/.claude/skills/revise-doc-style/SKILL.md"))
    world.say("2026-11-24T12:33:00Z", ("Read", "/r/docs/a.md"))
    world.say("2026-11-24T12:34:00Z", ("Bash", 'vale --minAlertLevel=warning "docs/a.md"'))
    world.say("2026-11-24T12:35:00Z", ("Bash", "python3 scripts/style/judge.py docs/a.md --base origin/v0"))
    docs_commit(world, "styled", "2026-11-24T12:36:00Z")
    world.say("2026-11-24T12:37:00Z", ("Bash", f"python3 scripts/docs_pr_metrics/draft_grade.py claude 9 {run}"
                                               f"--iteration {iteration} --commit {head(world)} docs/a.md <<'EOF'\n"
                                               "{\"grades\": [{\"p\": 0.77}]}\nEOF"))
    set_field(world, "Pages styled", "`docs/a.md`")
    set_field(world, "Vale and Jev judge results", "clean")
    set_field(world, "Style commit", f"`{head(world)}`")
    set_field(world, "Claude's final iteration", f"{iteration} at `{head(world)}`")


FINAL_GRADE = "Saved Claude's grade of the styled draft"


def test_the_style_pass_ends_with_a_commit_and_claudes_final_grade_unshown(world):
    at_step_8(world)
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}
    assert result["Committed the styled draft"]["status"] == result[FINAL_GRADE]["status"] == "missing"
    style_the_draft(world)
    _, out = world.script()
    assert all(s == "pass" for _, s in statuses(out)), statuses(out)
    assert {r["label"]: r for r in out["results"]}[FINAL_GRADE]["detail"] == "command not shown"
    assert "0.77" not in json.dumps(out)


def test_the_blind_grade_isnt_the_final_grade(world):
    at_step_8(world)
    style_the_draft(world, iteration=0)
    _, out = world.script()
    assert dict(statuses(out))[FINAL_GRADE] == "missing"


def test_style_reads_during_the_review_dont_end_its_window(world):
    # The review's revisions may read revise-doc-style or the guides; step 8 opens only at style-pass.md, so step 7's
    # later work still counts for step 7.
    finish_step_7(world)
    world.say("2026-11-24T11:01:00Z", ("Read", "/r/.claude/skills/revise-doc-style/SKILL.md"))
    world.say("2026-11-24T11:01:30Z", ("Bash", "cat .claude/style-guide/*.md"))
    tick(world, 7)
    world.say("2026-11-24T12:30:00Z", ("Read", STYLE_PASS))
    _, out = world.script("--step", "7")
    assert all(s == "pass" for _, s in statuses(out)), statuses(out)
    _, out = world.script()
    assert out["step"] == 8 and dict(statuses(out))[STYLE_GUIDES] == "missing"  # read before step 8 opened


def test_a_style_guide_read_doesnt_open_a_steps_window(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/revise-doc-style/SKILL.md"))
    world.write_checklist(ticked=(1, 2, 3))
    code, out = world.script()
    assert (code, out["step"], out["started"]) == (0, 4, False)


# --- steps that haven't started -----------------------------------------------------------------------------

def test_a_step_that_hasnt_started_gets_a_one_line_status(world):
    world.write_checklist(ticked=(1, 2, 3, 4, 5))
    out = subprocess.run([sys.executable, str(SCRIPT), "--checklist", str(world.checklist), "--transcript",
                          str(world.transcript)], capture_output=True, text=True, env=world.env())
    assert out.returncode == 0
    assert out.stdout.strip().splitlines() == [
        "Step 6 hasn't started: no read of `.claude/skills/grade-draft/SKILL.md` in its part of the "
        "transcript, and none of its checklist fields are filled."]


def test_a_filled_checklist_field_starts_a_step_without_its_read(world):
    world.write_checklist(ticked=(1, 2, 3, 4, 5, 6, 7, 8, 9), fields={"Claims Frances picked": "claims 1 and 3"})
    code, out = world.script()
    assert (code, out["step"], out["started"]) == (1, 10, True)
    assert dict(statuses(out))["Read `.claude/skills/extract-testable-claims/SKILL.md`"] == "missing"


def test_a_field_the_template_fills_doesnt_start_a_step(world):
    # Step 3's draft path is filled in the template, so it says nothing about whether step 3 began.
    world.write_checklist(ticked=(1, 2))
    _, out = world.script()
    assert (out["step"], out["started"]) == (3, False)


def test_a_step_without_a_skill_file_has_always_started(world):
    world.write_checklist(ticked=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11))
    _, out = world.script()
    assert (out["step"], out["started"]) == (12, True)


# --- hook ---------------------------------------------------------------------------------------------------

def test_hook_ignores_sessions_without_a_pipeline_checklist(world):
    world.checklist.unlink()
    assert world.hook() is None


def test_hook_ignores_another_sessions_checklist(world):
    assert world.hook(session_id="someone-else") is None


def test_hook_blocks_until_the_block_is_shown_verbatim(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    decision = world.hook()
    assert decision["decision"] == "block"
    block = decision["reason"].split("\n\n", 1)[1]
    assert "Step 1 evidence" in block and "evidence-id: step 1 ·" in block

    world.say("2026-11-24T11:00:00Z", ("text", "Step 1 report.\n\n" + block.replace("❌", "✅")))
    assert world.hook()["decision"] == "block"  # an edited block doesn't count

    world.say("2026-11-24T11:01:00Z", ("text", "Step 1 report.\n\n" + block + "\n\nThe read is missing because…"))
    assert world.hook() is None
    assert world.hook() is None  # a side question later doesn't need it again

    world.say("2026-11-24T11:02:00Z", ("Bash", "gh pr view 4321 --repo sensible-hq/sensible"))
    assert world.hook()["decision"] == "block"  # new evidence, new block


def test_hook_doesnt_ask_for_a_step_that_hasnt_started(world):
    assert world.hook() is None


def test_hook_asks_for_every_step_finished_since_the_last_block_shown(world):
    # An unattended run finishes steps 2 and 3 in one turn; the reply carries both blocks and step 4's.
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    block1 = world.hook()["reason"].split("\n\n", 1)[1]
    world.say("2026-11-24T10:01:00Z", ("text", block1))
    assert world.hook() is None
    world.say("2026-11-24T10:02:00Z", ("Read", "/r/.claude/skills/upload-pr-extractor/SKILL.md"))
    world.say("2026-11-24T10:03:00Z", ("Read", "/r/.claude/skills/json5-commenter/SKILL.md"))
    world.say("2026-11-24T10:04:00Z", ("Read", "/r/.claude/skills/create-docs-example/SKILL.md"))
    world.write_checklist(ticked=(1, 2, 3))
    decision = world.hook()
    assert "evidence for steps 2, 3, 4" in decision["reason"]
    blocks = decision["reason"].split("\n\n", 1)[1]
    assert [l for l in blocks.splitlines() if l.startswith("evidence-id")][0].startswith("evidence-id: step 2 ·")
    world.say("2026-11-24T10:05:00Z", ("text", "Steps 2 to 4.\n\n" + blocks))
    assert world.hook() is None


def test_hook_asks_for_a_ticked_step_even_when_the_next_hasnt_started(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.write_checklist(ticked=(1,))
    decision = world.hook()
    assert "evidence for step 1." in decision["reason"]
    world.say("2026-11-24T10:01:00Z", ("text", decision["reason"].split("\n\n", 1)[1]))
    assert world.hook() is None


def test_hook_doesnt_ask_again_for_steps_already_reported(world):
    # A block shown for step 2 means step 1 was reported before it, so step 1 isn't asked for again, even though
    # its evidence has changed since.
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.say("2026-11-24T10:01:00Z", ("Read", "/r/.claude/skills/upload-pr-extractor/SKILL.md"))
    world.write_checklist(ticked=(1,))
    decision = world.hook()
    assert "evidence for steps 1, 2." in decision["reason"]
    step2 = decision["reason"].split("\n\n", 1)[1].split("**Step 2 evidence")[1]
    world.say("2026-11-24T10:02:00Z", ("text", "**Step 2 evidence" + step2))
    assert world.hook() is None


def test_hook_accepts_the_block_in_last_assistant_message(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    block = world.hook()["reason"].split("\n\n", 1)[1]
    assert world.hook(last_assistant_message="Report\n" + block) is None


def test_hook_lets_the_stop_through_when_already_continuing(world):
    assert world.hook(stop_hook_active=True) is None


def test_hook_finds_the_checklist_in_a_worktree(world, tmp_path):
    wt = tmp_path / "wt"
    git(world.repo, "worktree", "add", "-q", str(wt), "-b", "feature")
    moved = wt / ".claude/sessions/run/checklist.md"
    moved.parent.mkdir(parents=True)
    moved.write_text(world.checklist.read_text())
    world.checklist.unlink()
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    assert world.hook()["decision"] == "block"


# Skills the pipeline runs that another open PR adds. Remove each once its PR merges.
PENDING_SKILLS: set[str] = set()


def test_spec_matches_the_skill_steps():
    import yaml
    spec = yaml.safe_load((REPO / ".claude/skills/pipeline-for-pr/evidence.yaml").read_text())
    skill = (REPO / ".claude/skills/pipeline-for-pr/SKILL.md").read_text()
    for n, checks in spec.items():
        assert f"## Step {n} " in skill
        for c in checks:
            if c["kind"] == "read" and c["path"] not in PENDING_SKILLS and "{field:" not in c["path"]:
                assert list(REPO.glob(c["path"])), c["path"]


@pytest.mark.parametrize("command,app,engine", [
    ('gh search code "page_range" --repo "$APP_REPO"', True, False),
    ("cd /r && gh search prs range --repo sensible-hq/sensible-app --json number", True, False),
    ('for q in a b; do gh search issues "$q" --repo "$ENGINE_REPO"; done', False, True),
    ('gh search prs "repo:sensible-hq/sensible page range"', False, True),
    ("gh search prs range --repo sensible-hq/sensible-docs", False, False),
    # The repo is in a variable, and the engine repo only appears in a later command.
    ('R=sensible-hq/sensible-app; gh search issues x --repo $R; gh pr view 4321 --repo sensible-hq/sensible', False, False),
    # Skill text being edited, not a search that ran.
    ('python3 - <<X\ns.replace("`gh search code x --repo \\"$APP_REPO\\"`")\nX', False, False),
])
def test_step1_search_patterns(command, app, engine):
    import re
    import yaml
    checks = {c.get("label"): c for c in yaml.safe_load(
        (REPO / ".claude/skills/pipeline-for-pr/evidence.yaml").read_text())[1]}
    assert bool(re.search(checks["Searched the app repo for UI changes"]["pattern"], command)) is app
    assert bool(re.search(checks["Searched engine repo issues or PRs"]["pattern"], command)) is engine


@pytest.mark.parametrize("command,counts", [
    ('gh pr list --repo "$ENGINE_REPO" --state open --limit 200 --json number,title,files', True),
    ("gh pr list --repo sensible-hq/sensible --json files,number --search page_range", True),
    ('gh pr list --repo "$ENGINE_REPO" --state merged --json number,files', False),
    ('gh pr list --repo "$ENGINE_REPO" --state open --json number,title', False),  # no files to compare
    ("gh pr list --repo sensible-hq/sensible-app --state open --json files", False),
])
def test_step1_related_engine_prs_pattern(command, counts):
    import re
    import yaml
    checks = {c.get("label"): c for c in yaml.safe_load(
        (REPO / ".claude/skills/pipeline-for-pr/evidence.yaml").read_text())[1]}
    assert bool(re.search(checks["Listed open engine PRs with their changed files"]["pattern"], command)) is counts


def test_cross_skill_references_name_existing_headings():
    """The pipeline names other skills' steps by heading, as the "Identify affected docs" step of
    `update-docs-from-pr`, so a renumbered skill doesn't break it. Each named heading must exist."""
    import re
    skill = "\n".join((REPO / f".claude/skills/pipeline-for-pr/{name}").read_text()
                      for name in ("SKILL.md", "style-pass.md"))
    refs = re.findall(r'"([^"]+)" step of `([a-z0-9-]+)`', skill)
    assert refs
    for heading, name in refs:
        headings = re.findall(r"^## Step \d+\s*[—:-]\s*(.+)$", (REPO / f".claude/skills/{name}/SKILL.md").read_text(), re.M)
        assert any(h.startswith(heading) for h in headings), (heading, name, headings)
    assert not re.search(r"\bsteps? \d+ of `?[a-z]+-[a-z-]+", skill), "name another skill's step by its heading"


def test_the_blind_grade_step_doesnt_show_claudes_grades(world):
    # Step 6's report comes before Frances grades, so its block mustn't carry Claude's grades from the command.
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/grade-draft/SKILL.md"))
    world.write_checklist(ticked=(1, 2, 3, 4, 5), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})
    label = "Saved Claude's blind iteration 0"
    world.say("2026-11-24T10:01:00Z", ("Bash", "draft_grade.py claude 9 --iteration 1 --commit abc1234 a.md <<'EOF'\n"
                                               "{\"grades\": [{\"p\": 0.7}]}\nEOF"))
    _, out = world.script()
    assert dict(statuses(out))[label] == "missing"  # a re-grade isn't the blind one
    world.say("2026-11-24T10:02:00Z", ("Bash", "draft_grade.py claude 9 --iteration 0 --commit abc1234 a.md <<'EOF'\n"
                                               "{\"grades\": [{\"p\": 0.7}]}\nEOF"))
    _, out = world.script()
    assert dict(statuses(out))[label] == "pass"
    assert "0.7" not in json.dumps(out) and "Frances" not in json.dumps(out)


# --- handoffs -----------------------------------------------------------------------------------------------

def set_field(world, name, value):
    text = world.checklist.read_text()
    lines = text.splitlines()
    i = next(i for i, l in enumerate(lines) if l.startswith(f"  - {name}:"))
    lines[i] = f"  - {name}: {value}"
    world.checklist.write_text("\n".join(lines) + "\n")


def at_step_2(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/research-feature/SKILL.md"))
    world.say("2026-11-24T11:00:00Z", ("Read", "/r/.claude/skills/upload-pr-extractor/SKILL.md"))
    world.write_checklist(ticked=(1,))
    write_brief(world)
    set_field(world, "Brief", f"`{BRIEF}`")


def test_a_step_must_read_its_input_in_its_own_window(world):
    at_step_2(world)
    world.say("2026-11-24T10:30:00Z", ("Read", f"/r/{BRIEF}"))  # step 1 wrote and read it; that isn't step 2's read
    world.records.sort(key=lambda r: r["timestamp"])
    world.say("2026-11-24T11:01:00Z", ("text", "ok"))
    _, out = world.script()
    assert dict(statuses(out))["Read the brief"] == "missing"
    world.say("2026-11-24T11:02:00Z", ("Bash", f"cat {BRIEF}"))
    _, out = world.script()
    assert dict(statuses(out))["Read the brief"] == "pass"


def test_an_output_is_found_from_its_checklist_field(world):
    at_step_2(world)
    _, out = world.script()
    assert dict(statuses(out))["Saved the settled config"] == "unverified"  # the field still has the template's path
    set_field(world, "Settled config", "`drafts/4321/cfg.json`")
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}["Saved the settled config"]
    assert (result["status"], result["detail"]) == ("missing", "no file matching `drafts/4321/cfg.json`")
    (world.repo / "drafts/4321").mkdir(parents=True)
    (world.repo / "drafts/4321/cfg.json").write_text("{}\n")
    _, out = world.script()
    assert dict(statuses(out))["Saved the settled config"] == "pass"


def test_drew_on_must_name_each_input(world):
    at_step_2(world)
    label = "`Drew on:` names the brief"
    _, out = world.script()
    assert dict(statuses(out))[label] == "missing"
    set_field(world, "Drew on", "the lender use case")
    _, out = world.script()
    assert dict(statuses(out))[label] == "missing"
    set_field(world, "Drew on", "`brief-a.md`: the lender use case, to pick a bank statement")
    _, out = world.script()
    assert dict(statuses(out))[label] == "pass"


def test_every_listed_page_must_exist(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/update-docs-from-pr/SKILL.md"))
    for n, skill in enumerate(["upload-pr-extractor", "json5-commenter", "create-docs-example",
                               "update-docs-from-pr"], 1):
        world.say(f"2026-11-24T10:0{n}:00Z", ("Read", f"/r/.claude/skills/{skill}/SKILL.md"))
    wt = world.repo.parent / "wt"
    git(world.repo, "worktree", "add", "-q", str(wt), "-b", "feature")
    (wt / "docs").mkdir()
    (wt / "docs/a.md").write_text("a\n")
    world.write_checklist(ticked=(1, 2, 3, 4), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})
    set_field(world, "Pages changed", "`docs/a.md`, a new `# Examples` section, and `docs/b c.md`")
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}["The changed pages exist"]
    assert (result["status"], result["detail"]) == ("missing", "no file matching `docs/b c.md`")
    (wt / "docs/b c.md").write_text("b\n")
    _, out = world.script()
    assert dict(statuses(out))["The changed pages exist"] == "pass"


# --- bash checks match only the command that ran -------------------------------------------------------------

# The sensible#3557 run's false pass: "Scored the claims" passed on this command, which only wrote a README that
# names score_claims.py, through a heredoc.
README_HEREDOC = """mkdir -p evals/mcp-search && git mv .claude/style-guide/doc-comparison-rubric.md evals/rubric_doc_comparison.md
cat > evals/README.md <<'EOF'
# Evals

| Eval | Where | Grades |
| --- | --- | --- |
| Testable-claim criteria | `.claude/skills/extract-testable-claims/criteria.md`, `cases.yaml` | Which doc claims are worth a test, scored by `score_claims.py` |
EOF
python3 scripts/style/check_registry.py | tail -1; python3 -m pytest -q scripts/style/test scripts/docs_pr_metrics/test 2>&1 | tail -1"""


FRANCES = "/r/.claude/skills/grade-draft/frances.md"


def at_step_10(world):
    for n, skill in enumerate(["research-feature", "upload-pr-extractor", "json5-commenter", "create-docs-example",
                               "update-docs-from-pr", "grade-draft", "gemini-review"]):
        world.say(f"2026-11-24T10:0{n}:00Z", ("Read", f"/r/.claude/skills/{skill}/SKILL.md"))
    world.say("2026-11-24T10:06:30Z", ("Read", STYLE_PASS))
    world.say("2026-11-24T10:07:00Z", ("Read", FRANCES))
    world.say("2026-11-24T10:08:00Z", ("Read", "/r/.claude/skills/extract-testable-claims/SKILL.md"))
    world.write_checklist(ticked=(1, 2, 3, 4, 5, 6, 7, 8, 9))


def test_a_script_named_in_a_heredoc_doesnt_count_as_run(world):
    at_step_10(world)
    world.say("2026-11-24T10:10:00Z", ("Bash", README_HEREDOC))
    _, out = world.script()
    assert dict(statuses(out))["Scored the claims"] == "missing"
    world.say("2026-11-24T10:11:00Z", ("Bash", "cd /r && python3 .claude/skills/extract-testable-claims/score_claims.py claims.json"))
    _, out = world.script()
    assert dict(statuses(out))["Scored the claims"] == "pass"


@pytest.mark.parametrize("command,ran", [
    (README_HEREDOC, False),
    ("python3 scripts/x/score_claims.py a.json", True),
    ("out=$(python3 scripts/x/score_claims.py a.json)", True),
    # A shell's -c argument runs, as the doc tests do through `bash -ic`.
    ("bash -ic 'cd /r && python3 scripts/x/score_claims.py \"docs/a b.md\"' 2>&1 | tail -5", True),
    ("bash -c 'echo score_claims.py'", False),
    ('git commit -m "$(cat <<\'EOF\'\nRan score_claims.py on the claims\nEOF\n)"', False),
    ('git commit -qm "Ran score_claims.py"', False),
    ('grep -rn "score_claims.py" .claude/skills', False),
    ("echo score_claims.py", False),
    ('python3 -c "import subprocess; subprocess.run([\'score_claims.py\'])"', False),
    ("ls  # then run score_claims.py", False),
    ('gh pr create --body "Runs score_claims.py on each claim"', False),
])
def test_executed_text_drops_text_that_doesnt_run(command, ran):
    sys.path.insert(0, str(SCRIPT.parent))
    import step_evidence
    assert ("score_claims.py" in step_evidence.executed_text(command)) is ran


@pytest.mark.parametrize("command", [
    'vale "docs/document extraction/portfolio.md"',
    'gh pr list --repo x --state all --search "sensible#4321"',
    'gh search code "page_range" --repo "$APP_REPO"',
])
def test_executed_text_keeps_single_line_quoted_arguments(command):
    sys.path.insert(0, str(SCRIPT.parent))
    import step_evidence
    assert step_evidence.executed_text(command) == command


# --- the Gemini review step and its gate ---------------------------------------------------------------------

GEMINI = "/r/.claude/skills/gemini-review/SKILL.md"
RUN_DIR = ".claude/sessions/run"


def at_step_7(world):
    for n, skill in enumerate(["research-feature", "upload-pr-extractor", "json5-commenter", "create-docs-example",
                               "update-docs-from-pr", "grade-draft"]):
        world.say(f"2026-11-24T10:0{n}:00Z", ("Read", f"/r/.claude/skills/{skill}/SKILL.md"))
    world.say("2026-11-24T11:00:00Z", ("Read", GEMINI))
    git(world.repo, "checkout", "-qb", "feature")
    world.write_checklist(ticked=(1, 2, 3, 4, 5, 6), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})


def head(world):
    return git(world.repo, "rev-parse", "--short=12", "HEAD").strip()


def feedback(world, k, result, ids=(), commit=None):
    path = world.repo / RUN_DIR / f"gemini-review-round-{k}.md"
    items = "".join(f"### {i}\n\nProblem: x\n\n" for i in ids)
    path.write_text(f"# Gemini review, round {k}\n\nRound: {k}\nResult: {result}\n"
                    f"Reviewed commit: {commit or head(world)}\n\n## Feedback on failing questions\n\n{items}")
    return path


def respond(world, k, answers):
    path = world.repo / RUN_DIR / f"gemini-review-round-{k}-response.md"
    path.write_text("# Response\n\n" + "".join(f"### {i}\n\n{a}\n\n" for i, a in answers.items()))
    return path


def fill_step_7(world, rounds, iterations="none: round 1 passed"):
    world.write_checklist(ticked=(1, 2, 3, 4, 5, 6), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})
    set_field(world, "Rounds", ", ".join(f"`{RUN_DIR}/gemini-review-round-{k}.md`" for k in rounds))
    set_field(world, "Responses", "see the folder")
    set_field(world, "Claude's iterations", iterations)
    set_field(world, "Gemini's investigation", "round 1: 6 tool calls, read the brief")
    for k in rounds:
        world.say(f"2026-11-24T12:0{k}:00Z", ("Read", f"/r/{RUN_DIR}/gemini-review-round-{k}.md"))


ROUNDS = "Every failed round before the last was answered and revised, and the review ended"
REGRADES = "Claude graded each revision before the next round"


def step_7_results(world):
    _, out = world.script("--step", "7")
    return {r["label"]: r for r in out["results"]}


def rounds_result(world):
    return step_7_results(world)[ROUNDS]


def regrade(world, k, ts):
    world.say(ts, ("Bash", f"python3 scripts/docs_pr_metrics/draft_grade.py claude 9 --iteration {k} --commit "
                           f"{head(world)} docs/a.md <<'EOF'\n{{\"grades\": [{{\"p\": 0.61}}]}}\nEOF"))


def test_gemini_review_run_must_be_the_command_not_heredoc_text(world):
    at_step_7(world)
    world.say("2026-11-24T11:01:00Z", ("Bash", "cat > notes.md <<'EOF'\npython3 scripts/gemini_review/review.py 9 --round 1\nEOF"))
    _, out = world.script("--step", "7")
    assert dict(statuses(out))["Ran the Gemini review on the docs PR"] == "missing"
    world.say("2026-11-24T11:02:00Z", ("Bash", "python3 scripts/gemini_review/review.py 9 --engine-pr 4321 --round 1"))
    _, out = world.script("--step", "7")
    assert dict(statuses(out))["Ran the Gemini review on the docs PR"] == "pass"


def test_a_passing_first_round_ends_the_review(world):
    at_step_7(world)
    assert rounds_result(world)["status"] == "missing"
    feedback(world, 1, "pass")
    fill_step_7(world, [1])
    result = rounds_result(world)
    assert (result["status"], result["detail"]) == ("pass", "1 round(s), and the review ended")
    assert step_7_results(world)[REGRADES]["status"] == "pass"


def test_a_failed_round_needs_a_response_to_every_id_and_a_docs_commit(world):
    at_step_7(world)
    docs_commit(world, "draft", "2026-11-24T10:30:00Z")
    feedback(world, 1, "fail", ["round-1-example-1", "round-1-gaps-missing"])
    fill_step_7(world, [1])
    assert "round 1 failed and has no" in rounds_result(world)["detail"]
    respond(world, 1, {"round-1-example-1": "Changed: used the lender case (commit 1a2b3c4)"})
    assert "doesn't answer round-1-gaps-missing" in rounds_result(world)["detail"]
    respond(world, 1, {"round-1-example-1": "Changed: used the lender case",  # no commit named
                       "round-1-gaps-missing": "Disagree: the prerequisite is linked on line 12."})
    assert "doesn't answer round-1-example-1" in rounds_result(world)["detail"]
    respond(world, 1, {"round-1-example-1": "Changed: used the lender case (commit 1a2b3c4)",
                       "round-1-gaps-missing": "Disagree: the prerequisite is linked on line 12."})
    assert "revise, grade the revision, and run round 2" in rounds_result(world)["detail"]
    feedback(world, 2, "pass")  # same commit as round 1: nothing was revised
    fill_step_7(world, [1, 2])
    assert "no docs commit between round 1" in rounds_result(world)["detail"]
    docs_commit(world, "revision", "2026-11-24T11:30:00Z")
    feedback(world, 2, "pass")
    result = rounds_result(world)
    assert (result["status"], result["detail"]) == ("pass", "2 round(s), and the review ended")


def reviewed_at(world, k, ts):
    path = world.repo / RUN_DIR / f"gemini-review-round-{k}.md"
    path.write_text(path.read_text().replace(f"Round: {k}\n", f"Round: {k}\nReviewed at: {ts}\n"))


def test_each_revision_needs_claudes_grade_between_the_rounds(world):
    at_step_7(world)
    docs_commit(world, "draft", "2026-11-24T10:30:00Z")
    feedback(world, 1, "fail", ["round-1-example-1"])
    reviewed_at(world, 1, "2026-11-24T11:10:00+00:00")
    respond(world, 1, {"round-1-example-1": "Changed: used the lender case (commit 1a2b3c4)"})
    docs_commit(world, "revision", "2026-11-24T11:20:00Z")
    regrade(world, 1, "2026-11-24T11:05:00Z")  # before round 1 was reviewed: not a grade of the revision
    regrade(world, 2, "2026-11-24T11:25:00Z")  # the wrong iteration
    feedback(world, 2, "pass")
    reviewed_at(world, 2, "2026-11-24T11:40:00+00:00")
    fill_step_7(world, [1, 2], iterations=f"1 at `{head(world)}`")
    result = step_7_results(world)[REGRADES]
    assert (result["status"], result["detail"]) == ("missing", "no grade saved for iteration 1, between round 1 and "
                                                               "round 2")
    regrade(world, 1, "2026-11-24T11:26:00Z")
    world.say("2026-11-24T11:30:00Z", ("Bash", "python3 scripts/gemini_review/review.py 9 --engine-pr 4321 --round 2"))
    results = step_7_results(world)
    assert (results[REGRADES]["status"], results[REGRADES]["detail"]) == ("pass", "1 iteration(s), command not shown")
    assert all(r["status"] == "pass" for r in results.values()), results
    assert "0.61" not in json.dumps(results)


def three_failed_rounds(world):
    at_step_7(world)
    for k in (1, 2, 3):
        docs_commit(world, f"draft{k}", f"2026-11-24T10:3{k}:00Z")
        feedback(world, k, "fail", [f"round-{k}-size-1"])
        reviewed_at(world, k, f"2026-11-24T11:1{k}:30+00:00")
        if k < 3:
            regrade(world, k, f"2026-11-24T11:1{k}:40Z")
            respond(world, k, {f"round-{k}-size-1": "Disagree: the reader needs both examples."})


def test_three_failed_rounds_end_the_review_without_revising_the_last(world):
    three_failed_rounds(world)
    fill_step_7(world, [1, 2, 3], iterations="1 and 2")
    results = step_7_results(world)
    assert (results[ROUNDS]["status"], results[ROUNDS]["detail"]) == ("pass", "3 round(s), and the review ended")
    assert results[REGRADES]["status"] == "pass"
    assert "pass" not in results[ROUNDS]["detail"].replace("passes", "")  # no hint of how the last round went


def test_the_review_is_capped_at_three_rounds_whatever_the_spec_says(world, tmp_path):
    three_failed_rounds(world)
    feedback(world, 4, "pass")
    fill_step_7(world, [1, 2, 3, 4], iterations="1 to 3")
    assert "4 rounds ran; the limit is 3" in rounds_result(world)["detail"]
    import yaml
    spec = yaml.safe_load((REPO / ".claude/skills/pipeline-for-pr/evidence.yaml").read_text())
    assert not any("max_rounds" in c for c in spec[7])  # the cap is the checker's constant, not a spec setting


def test_rounds_must_be_numbered_from_one(world):
    at_step_7(world)
    feedback(world, 2, "pass")
    fill_step_7(world, [2])
    assert "aren't numbered" in rounds_result(world)["detail"]


def finish_step_7(world):
    at_step_7(world)
    world.say("2026-11-24T11:02:00Z", ("Bash", "python3 scripts/gemini_review/review.py 9 --engine-pr 4321 --round 1"))
    feedback(world, 1, "pass")
    fill_step_7(world, [1])


GATE = "The Gemini review's evidence all passes"
STYLE_GATE = "The style pass's evidence all passes"
FRANCES_GATE = "Frances's grading step's evidence all passes"


def finish_step_8(world):
    at_step_8(world)
    style_the_draft(world)
    tick(world, 8)


def tick(world, n):
    world.checklist.write_text(world.checklist.read_text().replace(f"- [ ] **{n}.", f"- [x] **{n}."))


def test_frances_grades_after_the_review_and_the_style_pass_and_her_step_is_gated_on_both(world):
    finish_step_8(world)
    for n in (7, 8):
        _, out = world.script("--step", str(n))
        assert all(s == "pass" for _, s in statuses(out)), statuses(out)
    world.say("2026-11-24T13:00:00Z", ("Read", FRANCES))
    world.say("2026-11-24T13:01:00Z", ("Bash", "python3 scripts/docs_pr_metrics/draft_grade.py guess 9 <<'EOF'\n"
                                               "{\"guess\": [0.42, 0.5, 0.5, 0.5, 0.5]}\nEOF"))
    _, out = world.script()
    results = {r["label"]: r for r in out["results"]}
    assert out["step"] == 9 and results[GATE]["status"] == results[STYLE_GATE]["status"] == "pass"
    assert results["Saved Claude's guess of Frances's grades"]["status"] == "pass" and "0.42" not in json.dumps(out)
    assert results["Saved Frances's grades"]["status"] == "missing"
    world.say("2026-11-24T13:05:00Z", ("Bash", "python3 scripts/docs_pr_metrics/draft_grade.py frances 9 --commit "
                                               "abc1234 0.5 0.5 0.5 0.5 0.5"))
    set_field(world, "Claude's guess saved", "yes")
    set_field(world, "Frances's grades saved, and the commit she graded", "`abc1234`")
    set_field(world, "Frances's decision on items still in dispute", "none needed: a round passed")
    _, out = world.script()
    assert all(s == "pass" for _, s in statuses(out)), statuses(out)


def test_the_next_step_is_gated_on_the_gemini_review_the_style_pass_and_frances_grades(world):
    finish_step_8(world)
    world.say("2026-11-24T13:00:00Z", ("Read", FRANCES))
    tick(world, 9)
    world.say("2026-11-24T13:10:00Z", ("Read", "/r/.claude/skills/extract-testable-claims/SKILL.md"))
    _, out = world.script()
    results = {r["label"]: r for r in out["results"]}
    assert out["step"] == 10 and results[GATE]["status"] == results[STYLE_GATE]["status"] == "pass"
    assert results[FRANCES_GATE]["status"] == "missing" and "step 9 is blocking" in results[FRANCES_GATE]["detail"]
    set_field(world, "Vale and Jev judge results", "")
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}[STYLE_GATE]
    assert result["status"] == "missing" and "step 8 is blocking" in result["detail"]
    feedback(world, 1, "fail", ["round-1-example-1"])
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}[GATE]
    assert result["status"] == "missing" and "step 7 is blocking" in result["detail"]


def test_the_hook_blocks_a_started_step_while_the_gate_fails(world):
    at_step_7(world)
    feedback(world, 1, "fail", ["round-1-example-1"])
    world.write_checklist(ticked=(1, 2, 3, 4, 5, 6, 7), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})
    world.say("2026-11-24T13:00:00Z", ("Read", STYLE_PASS))
    decision = world.hook()
    assert decision["decision"] == "block"
    assert "Step 8 is blocked: The Gemini review's evidence all passes" in decision["reason"]
    blocks = decision["reason"].split("verbatim and unedited", 1)[1].split("\n\n", 1)[1]
    world.say("2026-11-24T13:01:00Z", ("text", blocks))
    decision = world.hook()  # showing the blocks doesn't clear the gate
    assert decision["decision"] == "block" and "Step 8 is blocked" in decision["reason"]
    assert world.hook(stop_hook_active=True) is None


def test_the_hook_blocks_a_later_step_started_without_ticking_the_gemini_review(world):
    at_step_7(world)
    world.say("2026-11-24T13:00:00Z", ("Read", STYLE_PASS))
    decision = world.hook()
    assert "Step 8 is blocked" in decision["reason"]


def test_the_hook_blocks_frances_grades_before_the_style_pass_is_done(world):
    at_step_8(world)
    world.say("2026-11-24T13:00:00Z", ("Read", FRANCES))
    decision = world.hook()
    assert "Step 9 is blocked: The style pass's evidence all passes" in decision["reason"]


def test_the_hook_blocks_extracting_claims_before_frances_grades(world):
    finish_step_8(world)
    world.say("2026-11-24T13:00:00Z", ("Read", FRANCES))
    world.say("2026-11-24T13:10:00Z", ("Read", "/r/.claude/skills/extract-testable-claims/SKILL.md"))
    decision = world.hook()
    assert "Step 10 is blocked: Frances's grading step's evidence all passes" in decision["reason"]


def test_the_hook_doesnt_gate_before_a_later_step_begins(world):
    at_step_7(world)
    decision = world.hook()
    assert "blocked" not in decision["reason"]  # it asks for step 7's block only


def test_a_skipped_gemini_review_passes_the_gate_with_its_reason(world):
    at_step_10(world)
    text = world.checklist.read_text().replace("- [x] **7. Gemini review**",
                                               "- [ ] **7. Gemini review**", 1)
    text = text.replace("- [ ] **7. Gemini review** (`gemini-review`, then `grade-draft claude` after each revision)",
                        "- [ ] **7. Gemini review** (`gemini-review`, then `grade-draft claude` after each revision)\n"
                        "  - Skipped: Frances said no gcloud login today")
    world.checklist.write_text(text)
    _, out = world.script("--step", "9")
    result = {r["label"]: r for r in out["results"]}[GATE]
    assert result["status"] == "pass" and "no gcloud login" in result["detail"]


# --- experiment runs ----------------------------------------------------------------------------------------

def experiment(world, label="no-style", skips=()):
    """Turn the checklist into an experiment run's: its label, and its skips on purpose under the header."""
    text = world.checklist.read_text().replace("Experiment run: none", f"Experiment run: {label}", 1)
    text = text.replace("Skipped on purpose: none",
                        "Skipped on purpose:" + "".join(f"\n- {what}: {why}" for what, why in skips), 1)
    world.checklist.write_text(text)


BLIND = "Saved Claude's blind iteration 0"
GRADE_0 = "python3 scripts/docs_pr_metrics/draft_grade.py claude 9 --iteration 0 --commit abc1234 a.md <<'EOF'\n" \
          "{\"grades\": [{\"p\": 0.7}]}\nEOF"


def at_step_6(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/grade-draft/SKILL.md"))
    world.write_checklist(ticked=(1, 2, 3, 4, 5), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})


def blind_result(world):
    _, out = world.script("--step", "6")
    return {r["label"]: r for r in out["results"]}[BLIND]


def test_the_template_is_a_main_run_with_no_skips(world):
    sys.path.insert(0, str(SCRIPT.parent))
    import step_evidence as se
    assert se.experiment_label(TEMPLATE) is None and se.deliberate_skips(TEMPLATE) == []
    checklist = se.parse_checklist(world.checklist)
    assert checklist["experiment"] is None and checklist["skips"] == []


MARKER = "The worktree's experiment marker matches the checklist's run"


def docs_worktree(world, marker=None):
    """The docs branch's worktree, `feature`, with an experiment marker committed in it if one is given."""
    wt = world.repo.parent / "wt"
    git(world.repo, "worktree", "add", "-q", str(wt), "-b", "feature")
    if marker is not None:
        (wt / ".claude").mkdir()
        (wt / ".claude/experiment-run.json").write_text(json.dumps(
            {"label": "no-style", "docs_pr": 9, "branch": "feature", "note": "is the style pass worth it?",
             "skipped": [], **marker}))
        git(wt, "add", ".")
        git(wt, "commit", "-qm", "Start the experiment")
    return wt


def marker_result(world):
    return {r["label"]: r for r in world.script("--step", "6")[1]["results"]}[MARKER]


def test_an_experiments_saves_need_no_flag_when_the_marker_matches(world):
    at_step_6(world)
    docs_worktree(world, {})
    experiment(world)
    world.say("2026-11-24T10:01:00Z", ("Bash", GRADE_0))
    assert blind_result(world)["status"] == "pass"
    result = marker_result(world)
    assert result["status"] == "pass" and result["detail"] == "the marker names run `no-style`"
    assert result["link"].endswith(".claude/experiment-run.json")


def test_an_experiment_needs_its_marker(world):
    at_step_6(world)
    experiment(world)
    result = marker_result(world)
    assert result["status"] == "missing" and "has no worktree to hold its marker" in result["detail"]
    docs_worktree(world)
    result = marker_result(world)
    assert result["status"] == "missing" and "would save to the main run" in result["detail"]


@pytest.mark.parametrize("marker,problem", [
    ({"label": "other"}, "the marker says run `other`, the checklist `no-style`"),
    ({"docs_pr": 10}, "the marker's docs PR is #10, the checklist's #9"),
    ({"skipped": ["step 7: no Gemini review"]}, "the marker skips step 7, the checklist nothing"),
    ({"branch": "elsewhere"}, "never leaves its experiment branch"),
])
def test_a_marker_that_doesnt_match_the_checklist_fails(world, marker, problem):
    at_step_6(world)
    docs_worktree(world, marker)
    experiment(world)
    result = marker_result(world)
    assert result["status"] == "missing" and problem in result["detail"]


def test_the_markers_skips_match_the_checklists(world):
    at_step_6(world)
    docs_worktree(world, {"skipped": ["Step 5 vale: the control", "full style pass: is it worth it?"]})
    experiment(world, skips=[("full style pass", "is it worth it?"), ("step 5 vale", "the control")])
    assert marker_result(world)["status"] == "pass"


def test_the_main_runs_worktree_holds_no_marker(world):
    at_step_6(world)
    assert marker_result(world)["status"] == "pass"  # no worktree yet, so no marker
    docs_worktree(world, {})
    result = marker_result(world)
    assert result["status"] == "missing" and "the checklist is the main run's" in result["detail"]


def test_the_main_run_passes_with_an_unmarked_worktree(world):
    at_step_6(world)
    docs_worktree(world)
    result = marker_result(world)
    assert result["status"] == "pass" and result["detail"] == "the main run, and its worktree has no marker"


def test_a_step_skipped_on_purpose_passes_its_gate_with_the_reason(world):
    finish_step_7(world)
    feedback(world, 1, "fail", ["round-1-example-1"])  # step 7's evidence would fail, but it's skipped on purpose
    world.say("2026-11-24T13:00:00Z", ("Read", STYLE_PASS))
    experiment(world, skips=[("step 7", "does the draft grade as well without Gemini?")])
    code, out = world.script()
    assert out["step"] == 8  # step 7 isn't the current step
    gate = {r["label"]: r for r in out["results"]}[GATE]
    assert gate["status"] == "skipped" and "on purpose: does the draft grade as well" in gate["detail"]
    step_7_line = next(n for n, l in enumerate(world.checklist.read_text().splitlines(), 1) if "**7. Gemini" in l)
    assert gate["link"] == f"{world.checklist}:{step_7_line}"
    code, out = world.script("--step", "7")
    assert code == 0 and statuses(out) == [("Step skipped on purpose", "skipped")]
    assert out["results"][0]["detail"] == "on purpose: does the draft grade as well without Gemini?"


def test_the_main_run_ignores_skips_on_purpose(world):
    finish_step_7(world)
    feedback(world, 1, "fail", ["round-1-example-1"])
    experiment(world, label="none", skips=[("step 7", "I said so")])
    _, out = world.script()
    assert out["step"] == 7 and any(s == "missing" for _, s in statuses(out))


def test_a_skip_needs_a_reason(world):
    finish_step_7(world)
    feedback(world, 1, "fail", ["round-1-example-1"])
    experiment(world, skips=[("step 7", "")])
    _, out = world.script()
    assert out["step"] == 7


def test_a_resource_skipped_on_purpose_shows_its_reason_in_place_of_its_check(world):
    at_step_8(world, skips=[("step 8 vale", "the control"), ("full style pass", "is the pass worth it?")])
    code, out = world.script("--step", "8")
    result = {r["label"]: r for r in out["results"]}
    assert result["Ran Vale on the changed pages"]["status"] == "skipped"
    assert result["Ran Vale on the changed pages"]["detail"] == "vale skipped on purpose: the control"
    assert result["Ran the Jev judge"]["status"] == "missing"  # not skipped, so it still has to run
    style = [r for label, r in result.items() if "style-guide" in label or "editorial" in label or "revise-doc" in label]
    assert len(style) == 3 and all(r["status"] == "skipped" for r in style)
    assert result[FINAL_GRADE]["status"] == "missing"  # skipping the pass's resources keeps the final grade


def test_a_resource_skipped_in_one_step_still_runs_in_others(world):
    # A skip written for the old drafting step no longer covers the style pass, which moved to step 8.
    at_step_8(world, skips=[("step 5 full style pass", "the control")])
    _, out = world.script("--step", "8")
    assert dict(statuses(out))["Read every style guide in `.claude/style-guide/`"] == "missing"


def test_an_experiment_opens_no_docs_pr(world):
    world.say("2026-11-24T10:00:00Z", ("Read", "/r/.claude/skills/create-docs-example/SKILL.md"))
    world.write_checklist(ticked=(1, 2, 3), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})
    experiment(world)
    _, out = world.script()
    result = {r["label"]: r for r in out["results"]}["Docs PR body lists the engine PR"]
    assert result["status"] == "skipped" and "opens no PR" in result["detail"]


def test_a_bad_label_on_the_checklist_is_bad_input(world):
    experiment(world, label="No Style")
    code, out = world.script()
    assert code == 2


def test_the_hook_doesnt_block_on_a_gate_skipped_on_purpose(world):
    at_step_7(world)
    world.write_checklist(ticked=(1, 2, 3, 4, 5, 6), header={"Docs branch": "feature", "Docs PR": "sensible-docs#9"})
    experiment(world, skips=[("step 7", "no Gemini review")])
    world.say("2026-11-24T13:00:00Z", ("Read", STYLE_PASS))
    decision = world.hook()
    assert decision is None or "blocked" not in decision["reason"]
    block = world.script()[1]
    assert {r["label"]: r for r in block["results"]}[GATE]["status"] == "skipped"
