"""Tests for scripts/gemini_review/review.py.

Gemini is faked: most tests pass review.main a poster that returns scripted generateContent replies, and one runs
the real HTTP path against a local server. `gh` and `gcloud` are stubs on PATH. Each test builds a throwaway git
repo as the docs worktree, with a base branch standing in for origin/v0.
"""
import http.server
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import review  # noqa: E402

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
RUBRIC = """# Rubric

Version: test-v1

Pass threshold: 0.7

## Questions

1. **example**: Does its example show a real situation?
2. **size**: Is it right-sized?
"""
FIXTURES = Path(__file__).resolve().parent / "fixtures"
PAGE = "# Batch\n\nSend a portfolio in one batch request.\n\nThe batch takes up to 100 documents.\n"
TOKEN = "ya29.secret-token-value"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV}).stdout


class World:
    def __init__(self, tmp: Path, monkeypatch):
        self.tmp = tmp
        self.wt = tmp / "wt"
        (self.wt / "docs").mkdir(parents=True)
        git(self.wt, "init", "-q", "-b", "base")
        (self.wt / "docs/batch.md").write_text("# Batch\n")
        (self.wt / "llms.txt").write_text("# Sensible docs index\n")
        git(self.wt, "add", ".")
        git(self.wt, "commit", "-qm", "base")
        git(self.wt, "checkout", "-qb", "feature")
        (self.wt / "docs/batch.md").write_text(PAGE)
        git(self.wt, "commit", "-qam", "Draft the batch page")
        self.session = self.wt / ".claude/sessions/run"
        self.session.mkdir(parents=True)
        self.store = tmp / "store"
        self.rubric = tmp / "rubric.md"
        self.rubric.write_text(RUBRIC)
        self.bin = tmp / "bin"
        self.bin.mkdir()
        self.gh_log = tmp / "gh.log"
        self.stub("gh", f'echo "$@" >> {self.gh_log}\n'
                  'case "$*" in\n'
                  '  "pr diff"*) echo "+ maxDocuments: 100";;\n'
                  '  *comments*) echo \'{"comments": [{"author": {"login": "a"}, "body": "lgtm"}], "reviews": []}\';;\n'
                  '  *) echo \'{"title": "Batch portfolios", "body": "Adds portfolio batches.", "state": "MERGED", "url": "u"}\';;\n'
                  'esac\n')
        self.stub("gcloud", f"echo {TOKEN}\n")
        monkeypatch.setenv("PATH", f"{self.bin}:{os.environ['PATH']}")
        monkeypatch.setenv("GEMINI_REVIEW_BASE", "base")
        monkeypatch.setattr(review, "BASE_REF", "base")
        self.save_record()

    def stub(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def save_record(self, record=None):
        """A record as grade-draft saves it, from the fixture: Claude's iteration 0 of the draft commit."""
        if record is None:
            record = json.loads((FIXTURES / "record-iterations.json").read_text())
            first = record["claude"]["iterations"][0]
            record["claude"]["iterations"] = [{**first, "commit": git(self.wt, "rev-parse", "--short", "HEAD").strip()}]
        path = self.store / "records/pr-9.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record))

    def regrade(self, k, commit=None):
        """Claude's iteration k, as draft_grade.py appends it."""
        record = self.record()
        its = record["claude"]["iterations"]
        its.append({**its[0], "iteration": k, "commit": commit or git(self.wt, "rev-parse", "--short", "HEAD").strip()})
        self.save_record(record)

    def frances_grades(self):
        record = self.record()
        record["frances"] = {"at": "2026-12-09T21:00:00+00:00", "rubric": "draft-grade-v2", "commit": "abc1234",
                             "grades": [0.5] * 5, "note": ""}
        self.save_record(record)

    def record(self):
        return json.loads((self.store / "records/pr-9.json").read_text())

    def args(self, k=1, *extra):
        return ["9", "--engine-pr", "4321", "--round", str(k), "--worktree", str(self.wt), "--session-dir",
                str(self.session), "--store", str(self.store), "--rubric", str(self.rubric), *extra]

    def commit_docs(self, text):
        (self.wt / "docs/batch.md").write_text(PAGE + text)
        git(self.wt, "commit", "-qam", "Revise the batch page")
        return git(self.wt, "rev-parse", "--short", "HEAD").strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    return World(tmp_path, monkeypatch)


def text_reply(text):
    return {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}}]}


def call_reply(*calls):
    return {"candidates": [{"content": {"role": "model", "parts": [
        {"functionCall": {"name": name, "args": args, "id": f"call_{i}"}} for i, (name, args) in enumerate(calls)]}}]}


def grades(example=0.31, size=0.84, quote="Send a portfolio in one batch request.", missing="", briefs=()):
    return {"questions": [
        {"key": "example", "case_against": "The example is invented.", "probability": example,
         "could_not_judge": missing,
         "feedback": [{"quote": quote, "problem": "No real reader.", "fix": "Use the lender's monthly batch."}]
         if example < 0.7 else []},
        {"key": "size", "case_against": "It might be short.", "probability": size, "could_not_judge": "",
         "feedback": []}],
        "brief_disagreements": list(briefs)}


class Poster:
    """Scripted Gemini replies, in order; records each request body."""

    def __init__(self, *replies):
        self.replies, self.bodies = list(replies), []

    def __call__(self, body):
        self.bodies.append(json.loads(json.dumps(body)))
        reply = self.replies.pop(0)
        return reply(body) if callable(reply) else reply


def passing_poster(**kw):
    return Poster(call_reply(("read_file", {"path": "docs/batch.md"})), text_reply("The case against."),
                  text_reply(json.dumps(grades(**kw))))


# --- one round end to end ----------------------------------------------------------------------------------

def test_a_round_runs_tools_writes_the_record_and_the_feedback_file(world, capsys):
    poster = passing_poster()
    assert review.main(world.args(), poster) == 1  # example is below the threshold, so the round fails
    first = poster.bodies[0]
    seed = first["contents"][0]["parts"][0]["text"]
    for part in ("# Rubric (version test-v1", "# Changed page: docs/batch.md", "# Diff of the changed pages",
                 "Adds portfolio batches.", "+ maxDocuments: 100", "# Sensible docs index"):
        assert part in seed
    assert "brief-batch.md" in seed and "# Brief" not in seed  # named for the tool, not included
    assert "assume the draft has problems" in first["systemInstruction"]["parts"][0]["text"].lower()
    tool_turn = poster.bodies[1]["contents"][-1]["parts"][0]["functionResponse"]
    assert tool_turn["id"] == "call_0" and "Send a portfolio" in tool_turn["response"]["result"]
    graded = poster.bodies[2]
    assert graded["generationConfig"]["responseMimeType"] == "application/json"
    assert graded["toolConfig"]["functionCallingConfig"]["mode"] == "NONE"

    rnd = world.record()["gemini"]["rounds"][0]
    assert [it["iteration"] for it in world.record()["claude"]["iterations"]] == [0]  # grade-draft's keys are kept
    assert (rnd["round"], rnd["rubric"], rnd["passed"], rnd["model"]) == (1, "test-v1", False, review.model_name())
    assert rnd["tool_calls"] == [{"n": 1, "name": "read_file", "args": {"path": "docs/batch.md"},
                                  "seconds": rnd["tool_calls"][0]["seconds"], "bytes": rnd["tool_calls"][0]["bytes"],
                                  "truncated": False}]
    t = rnd["timing"]
    assert (t["gemini_calls"], t["tool_calls"]) == (3, 1)
    assert t["seconds"] >= t["gemini_seconds"] + t["tool_seconds"] - 0.2
    assert rnd["case_against"] == "The case against."
    assert [f["id"] for f in rnd["feedback"]] == ["round-1-example-1"]
    out = (world.session / "gemini-review-round-1.md").read_text()
    assert "Result: fail" in out and "### round-1-example-1" in out and "> Send a portfolio in one batch request." in out
    assert "Suggested fix: Use the lender's monthly batch." in out
    assert "1. `read_file(path=\"docs/batch.md\")`" in out


def test_grades_are_never_printed_or_written_to_the_feedback_file(world, capsys):
    review.main(world.args(), passing_poster(example=0.31, size=0.84))
    printed = capsys.readouterr()
    for text in (printed.out + printed.err, (world.session / "gemini-review-round-1.md").read_text()):
        assert "0.31" not in text and "0.84" not in text and "probability" not in text
    saving, first, timing = printed.out.strip().split("\n")
    assert saving.startswith("Saving to the main run (no experiment marker in ")
    assert first == f"Round 1 failed. Feedback: {world.session / 'gemini-review-round-1.md'}"
    assert timing.startswith("Round 1 took ") and "Gemini " in timing and "Review so far: 1 round(s)" in timing


def test_a_round_where_every_question_passes(world, capsys):
    assert review.main(world.args(), passing_poster(example=0.8)) == 0
    assert "Round 1 passed." in capsys.readouterr().out
    out = (world.session / "gemini-review-round-1.md").read_text()
    assert "Result: pass" in out and "### round-" not in out


def test_feedback_ids_cover_missing_context_and_brief_disagreements(world):
    poster = Poster(call_reply(("read_file", {"path": ".claude/briefs/brief-batch.md"})), text_reply("case"),
                    text_reply(json.dumps(grades(quote="A line the draft doesn't have.",
                                                 missing="The engine PR's tests, to check the 100 limit.",
                                                 briefs=[{"brief": "Readers are lenders.", "why": "Insurers too."}]))))
    (world.wt / ".claude/briefs").mkdir(parents=True)
    (world.wt / ".claude/briefs/brief-batch.md").write_text("Readers are lenders.\n")
    review.main(world.args(), poster)
    rnd = world.record()["gemini"]["rounds"][0]
    assert rnd["read_brief"] is True
    ids = [f["id"] for f in rnd["feedback"]] + [m["id"] for m in rnd["could_not_judge"]] + \
          [b["id"] for b in rnd["brief_disagreements"]]
    assert ids == ["round-1-example-1", "round-1-example-missing", "round-1-brief-1"]
    out = (world.session / "gemini-review-round-1.md").read_text()
    assert review.ID_RE.findall(out) == ids
    assert "isn't verbatim in the changed pages" in out
    assert rnd["feedback"][0]["quote_found"] is False


# --- the tool loop -----------------------------------------------------------------------------------------

def test_the_call_cap_stops_running_tools(world, monkeypatch):
    monkeypatch.setattr(review, "MAX_TOOL_CALLS", 3)
    monkeypatch.setattr(review, "MAX_TURNS", 5)
    greedy = [call_reply(("list_dir", {"path": "docs"}), ("list_dir", {"path": "."})) for _ in range(5)]
    poster = Poster(*greedy, text_reply(json.dumps(grades(example=0.8))))
    assert review.main(world.args(), poster) == 0
    log = world.record()["gemini"]["rounds"][0]["tool_calls"]
    assert len(log) == 10
    assert [c.get("error") for c in log[:3]] == [None, None, None]
    assert all(c["error"] == "over the call limit, not run" for c in log[3:])
    last = poster.bodies[3]["contents"][-1]["parts"][0]["functionResponse"]["response"]["result"]
    assert "limit of 3 tool calls" in last


def test_tool_results_are_capped_in_bytes(world, monkeypatch):
    monkeypatch.setattr(review, "MAX_RESULT_BYTES", 50)
    log = []
    result = review.run_tool(world.wt, "read_file", {"path": "docs/batch.md"}, log)
    assert "[truncated:" in result and log[0]["truncated"] is True


@pytest.mark.parametrize("path,why", [
    ("/etc/passwd", "outside"),
    ("../outside.md", "outside"),
    ("docs/../../outside.md", "outside"),
    (".git/config", "git internals"),
    ("docs/.git/HEAD", "git internals"),
    (".env", "environment"),
    (".env.local", "environment"),
    (".claude/settings.json", "settings"),
    (".claude/settings.local.json", "settings"),
    ("link-out", "outside"),
    ("innocent.md", "environment"),
    ("docs/batch.md", None),
    (".claude/briefs/brief-batch.md", None),
])
def test_paths_are_sandboxed_to_the_worktree(world, path, why):
    (world.tmp / "outside.md").write_text("secret\n")
    (world.wt / "link-out").symlink_to(world.tmp / "outside.md")
    (world.wt / ".env").write_text("KEY=1\n")
    (world.wt / "innocent.md").symlink_to(world.wt / ".env")
    refused = review.refuse_path(world.wt, path)
    assert (refused is None) if why is None else (why in refused)
    if why:
        log = []
        assert review.run_tool(world.wt, "read_file", {"path": path}, log).startswith("error: refused")
        assert "secret" not in json.dumps(log) and "KEY=1" not in json.dumps(log)


def test_grep_and_list_stay_in_bounds(world):
    log = []
    assert "docs/batch.md:3:" in review.run_tool(world.wt, "grep_docs", {"pattern": "portfolio"}, log)
    assert review.run_tool(world.wt, "grep_docs", {"pattern": "x", "path": ".claude"}, log).startswith("error:")
    assert review.run_tool(world.wt, "grep_docs", {"pattern": "x", "path": "docs/../.."}, log).startswith("error:")
    assert review.run_tool(world.wt, "list_dir", {"path": ".."}, log).startswith("error: refused")
    assert ".git" not in review.run_tool(world.wt, "list_dir", {"path": "."}, log).split("\n")
    assert [bool(c.get("error")) for c in log] == [False, True, True, True, False]


@pytest.mark.parametrize("repo,allowed", [
    ("sensible-hq/sensible-docs", True),
    ("sensible-hq/sensible", True),
    ("sensible-hq/sensible-app", False),
    ("someone/sensible", False),
])
def test_pr_tool_allows_only_the_docs_and_engine_repos(world, repo, allowed):
    log = []
    result = review.run_tool(world.wt, "view_pr", {"repo": repo, "number": 12, "part": "comments"}, log)
    assert result.startswith("error:") is not allowed
    ran = world.gh_log.read_text() if world.gh_log.exists() else ""
    assert (f"--repo {repo}" in ran) is allowed


# --- schema validation and the retry -----------------------------------------------------------------------

def test_an_invalid_reply_is_retried_once_with_the_errors(world):
    bad = grades()
    bad["questions"][0]["feedback"] = []  # below the threshold with no feedback
    poster = Poster(text_reply("case"), text_reply(json.dumps(bad)), text_reply(json.dumps(grades())))
    assert review.main(world.args(), poster) == 1
    retry = poster.bodies[2]["contents"][-1]["parts"][0]["text"]
    assert "doesn't match the schema" in retry and "example: below the pass threshold" in retry
    assert world.record()["gemini"]["rounds"][0]["attempts"] == 2


def test_a_reply_that_never_validates_fails_loudly_and_records_no_pass(world, capsys):
    poster = Poster(text_reply("case"), text_reply("not json"), text_reply(json.dumps({"questions": []})))
    assert review.main(world.args(), poster) == 3
    assert "didn't match the schema after one retry" in capsys.readouterr().err
    gemini = world.record()["gemini"]
    assert gemini["rounds"] == [] and gemini["errors"][0]["passed"] is False
    assert not (world.session / "gemini-review-round-1.md").exists()


@pytest.mark.parametrize("mutate,error", [
    (lambda d: d["questions"].pop(), "exactly one entry for each key"),
    (lambda d: d["questions"][1].update(probability=1.4), "between 0 and 1"),
    (lambda d: d["questions"][1].update(probability="0.9"), "between 0 and 1"),
    (lambda d: d["questions"][0]["feedback"][0].update(fix=""), "non-empty `quote`, `problem`, and `fix`"),
    (lambda d: d["questions"][1].update(case_against=" "), "`case_against` can't be empty"),
    (lambda d: d.update(brief_disagreements=[{"brief": "x"}]), "brief_disagreements"),
])
def test_validation_errors(mutate, error):
    rubric = {"threshold": 0.7, "questions": [("example", ""), ("size", "")]}
    data = grades()
    mutate(data)
    assert any(error in e for e in review.validate(data, rubric))


def test_missing_context_can_stand_in_for_feedback():
    rubric = {"threshold": 0.7, "questions": [("example", ""), ("size", "")]}
    data = grades()
    data["questions"][0].update(feedback=[], could_not_judge="The brief, to know the reader.")
    assert review.validate(data, rubric) == []


# --- what a round needs first ------------------------------------------------------------------------------

def test_round_1_waits_for_claudes_blind_iteration_0(world, capsys):
    world.save_record({"pr": 9})
    assert review.main(world.args(), Poster()) == 2
    assert "no Claude iteration 0" in capsys.readouterr().err
    assert review.main(world.args(1, "--no-grade-check"), passing_poster()) == 1


def test_no_round_runs_once_frances_has_graded(world, capsys):
    world.frances_grades()
    assert review.main(world.args(), Poster()) == 2
    assert "Frances already graded #9" in capsys.readouterr().err


def test_a_record_from_before_iterations_reads_as_iteration_0(world):
    world.save_record(json.loads((FIXTURES / "record-before-iterations.json").read_text()))
    (it,) = review.claude_iterations(world.record())
    assert (it["iteration"], it["commit"], it["rubric"]) == (0, None, "draft-grade-v2")
    assert review.main(world.args(), passing_poster()) == 1
    assert world.record()["claude"]["guess"] == [0.5] * 5  # grade-draft's old keys are kept as they were


def fail_round_1_and_answer(world):
    review.main(world.args(), passing_poster())
    sha = world.commit_docs("A lender sends its month's statements in one batch.\n")
    (world.session / "gemini-review-round-1-response.md").write_text(
        f"### round-1-example-1\n\nChanged: the lender example (commit {sha})\n")
    return sha


def test_round_2_waits_for_claudes_grade_of_the_revision(world, capsys):
    fail_round_1_and_answer(world)
    assert review.main(world.args(2), Poster()) == 2
    assert "no Claude iteration 1" in capsys.readouterr().err
    world.regrade(1)
    assert review.main(world.args(2), passing_poster(example=0.8)) == 0
    assert [it["iteration"] for it in world.record()["claude"]["iterations"]] == [0, 1]


def test_the_regrade_must_be_of_a_commit_after_the_previous_round(world, capsys):
    reviewed = git(world.wt, "rev-parse", "--short", "HEAD").strip()
    fail_round_1_and_answer(world)
    world.regrade(1, commit=reviewed)  # the draft round 1 already reviewed, not the revision
    assert review.main(world.args(2), Poster()) == 2
    assert "neither the commit under review nor a commit after" in capsys.readouterr().err


def test_a_regrade_of_an_earlier_revision_commit_is_enough(world):
    first = fail_round_1_and_answer(world)
    world.commit_docs("A lender sends its month's statements in one batch, every month.\n")
    world.regrade(1, commit=first)
    assert review.main(world.args(2), passing_poster(example=0.8)) == 0


def test_a_regrade_of_a_commit_outside_the_branch_is_refused(world, capsys):
    fail_round_1_and_answer(world)
    world.regrade(1, commit="deadbeef")
    assert review.main(world.args(2), Poster()) == 2
    assert "isn't in the docs worktree" in capsys.readouterr().err


def test_a_saved_round_is_never_replaced(world, capsys):
    review.main(world.args(), passing_poster())
    assert review.main(world.args(), Poster()) == 2
    assert "round 1 is already saved" in capsys.readouterr().err
    assert len(world.record()["gemini"]["rounds"]) == 1


def test_the_last_round_says_not_to_revise(world, monkeypatch):
    monkeypatch.setattr(review, "MAX_ROUNDS", 1)
    review.main(world.args(), passing_poster())
    out = (world.session / "gemini-review-round-1.md").read_text()
    assert "This was the last round. Don't revise from it" in out and "Answer every id" not in out


def test_the_fixture_matches_what_draft_grade_writes(tmp_path, monkeypatch):
    """The record's `claude` key is written by draft_grade.py, from grade-draft in sensible-docs#882. Once that is
    in this branch, check the fixture against what it writes."""
    script = review.REPO / "scripts/docs_pr_metrics/draft_grade.py"
    if not script.exists():
        pytest.skip("draft_grade.py comes with sensible-docs#882")
    env = {**os.environ, "DOCS_EFFORT_DIR": str(tmp_path / "private" / "docs-effort")}
    grades = json.dumps({"grades": [{"p": 0.5, "why": "w"}] * 5})
    for k, sha in ((0, "0000000"), (1, "1111111")):
        subprocess.run([sys.executable, str(script), "claude", "9", "--iteration", str(k), "--commit", sha,
                        "docs/batch.md"], input=grades, text=True, check=True, env=env, capture_output=True)
    subprocess.run([sys.executable, str(script), "guess", "9"], input=json.dumps({"guess": [0.5] * 5}), text=True,
                   check=True, env=env, capture_output=True)
    written = json.loads((tmp_path / "private/draft-grades/records/pr-9.json").read_text())
    fixture = json.loads((FIXTURES / "record-iterations.json").read_text())

    def shape(value):
        if isinstance(value, dict):
            return {k: shape(v) for k, v in value.items()}
        return [shape(v) for v in value] if isinstance(value, list) else type(value).__name__

    assert shape(written) == shape(fixture)
    assert [it["commit"] for it in review.claude_iterations(written)] == ["0000000", "1111111"]


def test_the_next_round_needs_an_answer_to_every_id_and_a_docs_commit(world, capsys):
    review.main(world.args(), passing_poster())
    assert review.main(world.args(2), Poster()) == 2
    assert "answer round 1's feedback" in capsys.readouterr().err
    response = world.session / "gemini-review-round-1-response.md"
    response.write_text("### round-1-example-1\n\nChanged: the lender example\n")
    assert review.main(world.args(2), Poster()) == 2
    assert "doesn't answer: round-1-example-1" in capsys.readouterr().err
    sha = world.commit_docs("A lender sends its month's statements in one batch.\n")
    (world.wt / "docs/batch.md").write_text(PAGE + "uncommitted\n")
    response.write_text(f"### round-1-example-1\n\nChanged: the lender example (commit {sha})\n")
    assert review.main(world.args(2), Poster()) == 2
    assert "uncommitted changes to the draft" in capsys.readouterr().err
    git(world.wt, "checkout", "--", "docs")
    world.regrade(1)
    assert review.main(world.args(2), passing_poster(example=0.8)) == 0
    assert [r["round"] for r in world.record()["gemini"]["rounds"]] == [1, 2]
    second = (world.session / "gemini-review-round-2.md").read_text()
    assert f"Reviewed commit: {git(world.wt, 'rev-parse', '--short=12', 'HEAD').strip()}" in second


def test_a_round_needs_a_revision_commit_after_the_previous_round(world, capsys):
    review.main(world.args(), passing_poster())
    (world.session / "gemini-review-round-1-response.md").write_text(
        "### round-1-example-1\n\nDisagree: the example is the brief's lender case.\n")
    assert review.main(world.args(2), Poster()) == 2
    assert "no docs commit since round 1" in capsys.readouterr().err


def test_no_round_after_a_pass_or_past_the_third(world, capsys):
    review.main(world.args(), passing_poster(example=0.8))
    assert review.main(world.args(2), Poster()) == 2
    assert "round 1 passed" in capsys.readouterr().err
    assert review.main(world.args(4), Poster()) == 2
    assert "Frances grades the final draft" in capsys.readouterr().err


# --- the HTTP call -----------------------------------------------------------------------------------------

def test_the_http_call_sends_a_fresh_token_and_never_shows_it(world, monkeypatch, capsys):
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((self.headers["Authorization"], body))
            reply = (text_reply("case") if "generationConfig" not in body
                     else text_reply(json.dumps(grades(example=0.8))))
            data = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GEMINI_ENDPOINT", f"http://127.0.0.1:{server.server_port}/generate")
    try:
        assert review.main(world.args()) == 0
    finally:
        server.shutdown()
    assert [auth for auth, _ in seen] == [f"Bearer {TOKEN}"] * 2
    printed = capsys.readouterr()
    assert TOKEN not in printed.out + printed.err + (world.store / "records/pr-9.json").read_text()


def test_an_http_error_fails_the_round(world, monkeypatch, capsys):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.send_response(429)
            self.end_headers()
            self.wfile.write(b'{"error": {"message": "quota"}}')

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GEMINI_ENDPOINT", f"http://127.0.0.1:{server.server_port}/generate")
    try:
        assert review.main(world.args()) == 3
    finally:
        server.shutdown()
    err = capsys.readouterr().err
    assert "HTTP 429" in err and TOKEN not in err


def test_round_timing_splits_the_time_and_measures_the_gap_since_the_last_round():
    result = {"clock": {"model_seconds": 12.0, "model_calls": 4},
              "tool_calls": [{"seconds": 1.5}, {"seconds": 0.5}]}
    previous = {"round": 1, "at": "2026-12-09T20:00:00+00:00"}
    t = review.round_timing(review.time.monotonic() - 20, "2026-12-09T20:10:00+00:00", result, previous)
    assert (t["gemini_seconds"], t["gemini_calls"], t["tool_seconds"], t["tool_calls"]) == (12.0, 4, 2.0, 2)
    assert 5.5 <= t["other_seconds"] <= 6.5
    assert t["since_previous_round_seconds"] == 600.0
    line = review.timing_line({"round": 2, "timing": t}, [{"timing": {"seconds": 30}}, {"timing": t}])
    assert "Round 2 took 20s: Gemini 12s over 4 calls, tools 2s over 2 calls" in line
    assert "2 round(s), 50s in review.py, 10m00s between rounds." in line


def test_prompts_live_in_files_and_fill_every_placeholder():
    filled = {"task.md": dict(docs_pr=1, engine_pr=2, later_round="", max_tool_calls=30),
              "later-round.md": dict(round=2, previous_round=1), "grade.md": dict(threshold=0.7),
              "schema-retry.md": dict(errors="- x"), "call-limit.md": dict(max_tool_calls=30), "system.md": {}}
    for name, values in filled.items():
        assert "$" not in review.prompt(name, **values)
    with pytest.raises(KeyError):
        review.prompt("grade.md")
    declared = {d["name"] for d in review.TOOL_DECLARATIONS[0]["functionDeclarations"]}
    assert declared == set(review.TOOLS)
    view_pr = next(d for d in review.TOOL_DECLARATIONS[0]["functionDeclarations"] if d["name"] == "view_pr")
    assert set(view_pr["parameters"]["properties"]["repo"]["enum"]) == review.PR_REPOS
    rubric = {"questions": [("a", ""), ("b", "")], "threshold": 0.7}
    assert review.schema(rubric)["properties"]["questions"]["items"]["properties"]["key"]["enum"] == ["a", "b"]


# --- experiment runs --------------------------------------------------------------------------------------

RUN = "no-style"
NOTE = "is the style pass worth it?"


def experiment(world, label=RUN):
    """The run's own worktree, as the experiment-run skill makes it: a branch off the base, the draft, and the marker
    committed on it, with its checklist."""
    wt = world.tmp / f"wt-run-{label}"
    branch = f"feature-run-{label}"
    git(world.wt, "worktree", "add", "-q", str(wt), "-b", branch, "base")
    (wt / "docs/batch.md").write_text(PAGE)
    (wt / ".claude").mkdir(exist_ok=True)
    (wt / ".claude/experiment-run.json").write_text(json.dumps(
        {"label": label, "docs_pr": 9, "branch": branch, "note": NOTE,
         "skipped": ["step 5 full style pass: the control"]}))
    session = wt / f".claude/sessions/run-{label}"
    session.mkdir(parents=True)
    (session / "checklist.md").write_text(f"# Checklist: pipeline for sensible#4321\n\nExperiment run: {label}\n")
    git(wt, "add", ".")
    git(wt, "commit", "-qm", "Draft the batch page in the experiment")
    return wt


def run_record(world, wt, run=RUN, **extra):
    """The run's record as draft_grade.py starts it: the run object and Claude's iteration 0 of the run's commit."""
    record = json.loads((FIXTURES / "record-iterations.json").read_text())
    first = record["claude"]["iterations"][0]
    record["claude"]["iterations"] = [{**first, "commit": git(wt, "rev-parse", "--short", "HEAD").strip()}]
    record["run"] = {"label": run, "started": "2026-12-10T18:00:00+00:00", "note": NOTE,
                     "skipped": ["step 5 full style pass: the control"]}
    record.update(extra)
    path = world.store / "records" / "runs" / run / "pr-9.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record))
    return path


def run_args(world, k=1, *extra):
    """No --worktree, --session-dir, or --run: the script takes all three from the worktree it runs in."""
    return ["9", "--engine-pr", "4321", "--round", str(k), "--store", str(world.store), "--rubric",
            str(world.rubric), *extra]


def test_a_round_run_from_the_runs_worktree_saves_to_its_record(world, monkeypatch, capsys):
    world.frances_grades()  # the main run is over, which refuses any round in it
    main = world.store / "records/pr-9.json"
    before = main.read_bytes()
    wt = experiment(world)
    path = run_record(world, wt)
    monkeypatch.chdir(wt / "docs")
    assert review.main(run_args(world), passing_poster()) == 1
    assert f"Saving to run `no-style` ({wt / '.claude/experiment-run.json'})." in capsys.readouterr().out
    assert main.read_bytes() == before
    record = json.loads(path.read_text())
    assert [r["round"] for r in record["gemini"]["rounds"]] == [1] and record["run"]["label"] == RUN
    assert (wt / ".claude/sessions/run-no-style/gemini-review-round-1.md").is_file()
    assert not (world.session / "gemini-review-round-1.md").exists()
    assert review.main(run_args(world), Poster()) == 2  # round 1 is already saved in the run


def test_a_flag_that_disagrees_with_the_marker_is_refused(world, monkeypatch, capsys):
    wt = experiment(world)
    run_record(world, wt)
    monkeypatch.chdir(wt)
    assert review.main(run_args(world, 1, "--run", "other"), Poster()) == 2
    assert "--run says run `other`" in capsys.readouterr().err
    assert review.main(run_args(world, 1, "--run", "main"), Poster()) == 2
    assert "--run says the main run" in capsys.readouterr().err


def test_every_refusal_applies_within_the_run(world, monkeypatch, capsys):
    wt = experiment(world)
    monkeypatch.chdir(wt)
    assert review.main(run_args(world), Poster()) == 2
    assert "#9 in run `no-style` has no Claude iteration 0" in capsys.readouterr().err
    run_record(world, wt, frances={"at": "x", "rubric": "draft-grade-v2", "commit": "abc1234", "grades": [0.5] * 5})
    assert review.main(run_args(world), Poster()) == 2
    assert "Frances already graded #9 in run `no-style`" in capsys.readouterr().err
    monkeypatch.chdir(world.tmp)
    assert review.main(world.args(), passing_poster()) == 1  # the main run's round 1 is unaffected
    assert "Saving to the main run" in capsys.readouterr().out


def test_a_round_that_starts_a_runs_record_takes_the_markers_note(world, monkeypatch):
    wt = experiment(world)
    monkeypatch.chdir(wt)
    assert review.main(run_args(world, 1, "--no-grade-check"), passing_poster()) == 1
    record = json.loads((world.store / "records/runs/no-style/pr-9.json").read_text())
    assert record["run"]["note"] == NOTE and record["run"]["skipped"] == ["step 5 full style pass: the control"]


def test_a_bad_label_is_refused(world, capsys):
    assert review.main(world.args(1, "--run", "No Style"), Poster()) == 2
    assert "isn't a run label" in capsys.readouterr().err


def test_commit_messages_name_the_run(world, monkeypatch):
    messages = []
    monkeypatch.setattr(review, "private_store", lambda: (lambda store: None, lambda store, msg: messages.append(msg)))
    wt = experiment(world)
    run_record(world, wt)
    monkeypatch.chdir(wt)
    review.main(run_args(world), passing_poster())
    monkeypatch.chdir(world.tmp)
    review.main(world.args(), passing_poster())
    assert messages == ["#9 (run no-style): Gemini review round 1 failed", "#9: Gemini review round 1 failed"]


def test_the_session_folder_is_the_runs_checklist(world, capsys):
    sessions = world.wt / ".claude/sessions"
    for folder, line in (("a-main", "Experiment run: none"), ("b-run", "Experiment run: no-style"),
                         ("c-other", "Experiment run: other"), ("d-old", None)):
        (sessions / folder).mkdir(parents=True, exist_ok=True)
        text = "# Checklist: pipeline for sensible#4321\n\n" + (line + "\n" if line else "")
        (sessions / folder / "checklist.md").write_text(text)
    assert review.find_session_dir(world.wt, 4321) == sessions / "a-main"
    assert review.find_session_dir(world.wt, 4321, "no-style") == sessions / "b-run"
    (sessions / "a-main/checklist.md").unlink()
    assert review.find_session_dir(world.wt, 4321) == sessions / "d-old"  # a checklist from before experiment runs
    with pytest.raises(review.Refused, match="run `missing`'s"):
        review.find_session_dir(world.wt, 4321, "missing")


def test_with_the_flag_and_no_worktree_the_worktree_is_the_runs_branch(world, monkeypatch):
    calls = []

    def fake_run(cmd, cwd=None, timeout=60):
        calls.append(cmd)
        out = ('{"headRefName": "fe_batch_docs"}' if cmd[0] == "gh" else
               "worktree /w/main\nbranch refs/heads/v0\n\nworktree /w/docs\nbranch refs/heads/fe_batch_docs\n\n"
               "worktree /w/run\nbranch refs/heads/fe_batch_docs-run-no-style\n")
        return subprocess.CompletedProcess(cmd, 0, out, "")

    monkeypatch.setattr(review, "run", fake_run)
    assert review.find_worktree(9) == Path("/w/docs")
    assert review.find_worktree(9, "no-style") == Path("/w/run")
    with pytest.raises(review.Refused, match="fe_batch_docs-run-other"):
        review.find_worktree(9, "other")


def test_openapi_specs_are_part_of_the_draft_and_generated_stubs_are_not(world):
    (world.wt / "reference/Extraction").mkdir(parents=True)
    (world.wt / "reference/openapi_extraction.json").write_text('{"paths": {}}\n')
    (world.wt / "reference/Extraction/delete-extraction.md").write_text("---\napi: {}\n---\n")
    git(world.wt, "add", ".")
    git(world.wt, "commit", "-qm", "Document the delete endpoint")
    assert review.changed_pages(world.wt) == ["docs/batch.md", "reference/openapi_extraction.json"]
