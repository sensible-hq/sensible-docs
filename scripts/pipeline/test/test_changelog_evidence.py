"""Tests for the changelog run's checklist in scripts/pipeline/step_evidence.py and the Stop hook.

Each test builds a throwaway git repo with a changelog checklist, made from .claude/skills/changelog/
checklist-template.md, and a fake session transcript, then runs the script or the hook the way Claude Code does.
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
SESSION = "99999999-2222-3333-4444-555555555555"
TEMPLATE = (REPO / ".claude/skills/changelog/checklist-template.md").read_text()
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
SLACK = "mcp__claude_ai_Slack__slack_search_public_and_private"
PRS = "drafts/prs-december-2026.md"
STEP1_FIELDS = {"Release notes covered": "2026-11-17 to 2026-12-08", "PRs draft URL": "https://x/prs",
                "Cursor fetched through": "2026-12-08"}
GOOD_PRS = """## Release notes fetched 2026-12-08

### 2026-11-17

- Extract unmatched pages with a fallback doc type (#3523) `/* hold: open questions with engineering */`
- Read PDF pages whose dictionary ends with a key (#3526) `/* skip: bug fix */`
- Rename `omit` to `ocrIfMissing` (#3533) ``/* document: announce as `ocrIfMissing` */``
"""


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV}).stdout


class World:
    def __init__(self, tmp: Path):
        self.repo = tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "v0")
        (self.repo / "README.md").write_text("base\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-qm", "base")
        self.checklist = self.repo / ".claude/sessions/changelog-december-2026/checklist.md"
        self.checklist.parent.mkdir(parents=True)
        self.transcript = tmp / "projects" / f"{SESSION}.jsonl"
        self.transcript.parent.mkdir()
        self.records: list[dict] = []
        self.write_checklist()

    def write_checklist(self, ticked=(), fields=None):
        text = TEMPLATE.replace("<month>-<year>", "december-2026").replace("<session-id>", SESSION)
        text = text.replace("<session-name>", "changelog-december-2026")
        for n in ticked:
            text = text.replace(f"- [ ] **{n}.", f"- [x] **{n}.")
        for name, value in (fields or {}).items():
            text = text.replace(f"  - {name}:", f"  - {name}: {value}", 1)
        self.checklist.write_text(text)

    def write(self, path: str, text: str):
        full = self.repo / path
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(text)

    def say(self, ts: str, kind: str, value: str):
        key = {"Read": "file_path", "Bash": "command"}[kind]
        self.records.append({"type": "assistant", "timestamp": ts, "message": {"content": [
            {"type": "tool_use", "name": kind, "input": {key: value}}]}})
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in self.records))

    def tool(self, ts: str, name: str, **inp):
        self.records.append({"type": "assistant", "timestamp": ts, "message": {"content": [
            {"type": "tool_use", "id": f"toolu_{len(self.records)}", "name": name, "input": inp}]}})
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in self.records))

    def text(self, ts: str, value: str):
        self.records.append({"type": "assistant", "timestamp": ts,
                             "message": {"content": [{"type": "text", "text": value}]}})
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in self.records))

    def script(self, *extra):
        out = subprocess.run([sys.executable, str(SCRIPT), "--checklist", str(self.checklist), "--transcript",
                              str(self.transcript), "--json", *extra], capture_output=True, text=True,
                             env={**os.environ, **GIT_ENV})
        return out.returncode, json.loads(out.stdout) if out.stdout.startswith("{") else out.stdout + out.stderr

    def hook(self, **event):
        payload = {"session_id": SESSION, "transcript_path": str(self.transcript), "cwd": str(self.repo), **event}
        out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                             env={**os.environ, **GIT_ENV})
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout) if out.stdout.strip() else None


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def statuses(outcome):
    return {r["label"]: r["status"] for r in outcome["results"]}


def fetch(world, prs=GOOD_PRS):
    """A full step 1: the fetch skill and the rules read, the cursor check, the Slack search, and the push."""
    world.say("2026-12-08T10:00:00Z", "Read", "/x/repo/.claude/skills/changelog/fetch-release-prs.md")
    world.say("2026-12-08T10:01:00Z", "Bash", "python .claude/skills/changelog/scripts/publish_changelog.py --list")
    world.tool("2026-12-08T10:02:00Z", SLACK, keywords=["release", "notes"], filters="in:engineering")
    world.say("2026-12-08T10:03:00Z", "Read", "/x/repo/.claude/skills/changelog/references/categorization-rules.md")
    world.write(PRS, prs)
    world.say("2026-12-08T10:04:00Z", "Bash",
              f'python .claude/skills/changelog/scripts/publish_changelog.py "prs-december-2026" < {PRS}')
    world.write_checklist(fields=STEP1_FIELDS)


def test_step1_passes_with_every_disposition_visible(world):
    fetch(world)
    code, outcome = world.script("--step", "1")
    assert code == 0, outcome
    assert all(s == "pass" for s in statuses(outcome).values()), statuses(outcome)


def test_a_disposition_in_an_mdx_comment_fails(world):
    fetch(world, GOOD_PRS + "- Block an IP on the auth routes (#3489) {/* skip: security */}\n")
    code, outcome = world.script("--step", "1")
    assert code == 1
    s = statuses(outcome)
    assert s["Every release-note PR has a visible disposition"] == "missing"
    assert s["No disposition is hidden in a comment"] == "missing"


def test_a_pr_without_a_disposition_fails_with_its_line(world):
    fetch(world, GOOD_PRS + "- Remove the exp1 stage (#3578)\n")
    code, outcome = world.script("--step", "1")
    result = next(r for r in outcome["results"] if r["label"] == "Every release-note PR has a visible disposition")
    assert result["status"] == "missing"
    assert "1 of 4" in result["detail"] and result["link"].endswith(f"{PRS}:8")


def test_step1_needs_the_slack_search_and_the_push(world):
    world.say("2026-12-08T10:00:00Z", "Read", "/x/repo/.claude/skills/changelog/fetch-release-prs.md")
    world.write(PRS, GOOD_PRS)
    code, outcome = world.script("--step", "1")
    s = statuses(outcome)
    assert s["Searched #engineering for release notes"] == "missing"
    assert s["Pushed the PRs draft to readme.io"] == "missing"
    assert s["Checked readme.io for published changelogs the cursor lacks"] == "missing"


def test_step2_has_started_once_step1_is_ticked_and_needs_frances_calls(world):
    fetch(world)
    world.write_checklist(ticked=[1], fields=STEP1_FIELDS)
    code, outcome = world.script()
    assert outcome["step"] == 2 and outcome["started"]
    assert statuses(outcome) == {"Checklist fields filled": "missing"}


def test_the_cursor_check_fills_in_the_month(world):
    world.write_checklist(ticked=[1, 2, 3, 4, 5, 6], fields={**STEP1_FIELDS, "Published URL": "https://x/december-2026"})
    world.say("2026-12-20T10:00:00Z", "Read", "/x/repo/.claude/skills/changelog/checklist.md")
    cursor = ".claude/skills/changelog/release-notes-cursor.yaml"
    world.write(cursor, 'changelog_history:\n  - changelog: "november-2026"\n')
    _, outcome = world.script("--step", "7")
    assert statuses(outcome)["The cursor records the published changelog"] == "missing"
    world.write(cursor, 'changelog_history:\n  - changelog: "december-2026"\n')
    _, outcome = world.script("--step", "7")
    assert statuses(outcome)["The cursor records the published changelog"] == "pass"


def test_the_hook_asks_for_a_changelog_steps_block_then_lets_it_through(world):
    fetch(world)
    blocked = world.hook()
    assert blocked and blocked["decision"] == "block"
    assert "This is a changelog session" in blocked["reason"]
    block = blocked["reason"].split("\n\n", 1)[1]
    world.text("2026-12-08T10:05:00Z", "Step 1 is done.\n\n" + block)
    assert world.hook() is None


def test_the_hook_ignores_a_session_not_on_the_checklist(world):
    fetch(world)
    payload_world_session = world.hook(session_id="00000000-0000-0000-0000-000000000000")
    assert payload_world_session is None


FINAL_FIELDS = {"Pulled at": "2026-12-15T18:44Z", "Fixes pushed": "configs; portfolio link",
                "Left as is, with why": "TFIDF is the method's name"}


def test_the_final_step_needs_the_pull_vale_link_check_and_guarded_push(world):
    world.write_checklist(ticked=[1, 2, 3, 4, 5], fields={**STEP1_FIELDS, **FINAL_FIELDS})
    world.say("2026-12-15T18:40:00Z", "Read", "/x/repo/.claude/skills/changelog/final-steps.md")
    world.say("2026-12-15T18:41:00Z", "Bash",
              "python3 .claude/skills/changelog/scripts/pull_changelog.py december-2026 drafts/x.pulled.md")
    world.say("2026-12-15T18:42:00Z", "Bash", "vale --minAlertLevel=suggestion drafts/december-2026-changelog.md")
    world.say("2026-12-15T18:43:00Z", "Bash",
              "python3 .claude/skills/changelog/scripts/check_links.py drafts/december-2026-changelog.md")
    _, outcome = world.script("--step", "6")
    assert statuses(outcome)["Pushed the fixes only if the page was unchanged"] == "missing"
    world.say("2026-12-15T18:44:00Z", "Bash", "python3 .claude/skills/changelog/scripts/push_changelog.py "
              "december-2026 drafts/x.pulled.md drafts/december-2026-changelog.md")
    code, outcome = world.script("--step", "6")
    assert code == 0, statuses(outcome)


def test_the_final_step_hasnt_started_until_final_steps_is_read(world):
    world.write_checklist(ticked=[1, 2, 3, 4, 5], fields=STEP1_FIELDS)
    code, outcome = world.script("--step", "6")
    assert code == 0 and not outcome["started"]


sys.path.insert(0, str(REPO / ".claude/skills/changelog/scripts"))
import check_links  # noqa: E402


def test_check_links_passes_internal_links_and_flags_the_rest(tmp_path):
    (tmp_path / "docs/a").mkdir(parents=True)
    (tmp_path / "docs/a/variables.md").write_text("---\nhidden: false\n---\n## Type variables\n")
    (tmp_path / "docs/a/old.md").write_text("---\nhidden: true\n---\n# Old\n")
    (tmp_path / "docs/sections").mkdir()
    (tmp_path / "docs/sections/index.md").write_text("# Sections\n")
    (tmp_path / "reference/c").mkdir(parents=True)
    (tmp_path / "reference/c/create-configuration.md").write_text("# Create\n")
    good = ("[v](doc:variables#type-variables) [s](doc:sections) [c](ref:create-configuration) "
            "[o](doc:old)")
    ok, problems, notes = check_links.check(good, tmp_path)
    assert len(ok) == 4 and problems == []
    assert notes == ["line 1: doc:old links a hidden page, docs/a/old.md"]
    bad = ("[p](https://docs.sensible.so/docs/x) [n](doc:nope) [a](doc:variables#nope) "
           "[r](reference:create-configuration)\n"
           "see https://example.com <!-- DOC LINK NEEDED -->")
    _, problems, _ = check_links.check(bad, tmp_path)
    assert [p.split(": ", 1)[1] for p in problems] == [
        "[p](https://docs.sensible.so/docs/x) isn't a doc: or ref: link",
        "doc:nope has no page under docs",
        "doc:variables#nope has no heading #nope in docs/a/variables.md",
        "[r](reference:create-configuration) uses reference:, which ReadMe renders as a dead link; use ref:",
        "DOC LINK NEEDED marker",
        "bare URL https://example.com",
    ]
