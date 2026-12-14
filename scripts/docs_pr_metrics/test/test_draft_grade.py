import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import draft_grade as G  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "draft_grade.py"
GRADES = {"grades": [{"p": 0.8, "why": "fits"}, {"p": 0.4, "why": "invented"}, {"p": 0.7, "why": "ok"},
                     {"p": 0.6, "why": "one gap"}, {"p": 0.9, "why": "short"}]}
REGRADE = {"grades": [{"p": 0.8, "why": "fits"}, {"p": 0.6, "why": "the lender case"}, {"p": 0.7, "why": "ok"},
                      {"p": 0.7, "why": "gap closed"}, {"p": 0.9, "why": "short"}]}
GUESS = {"guess": [0.7, 0.3, 0.6, 0.5, 0.8]}
PAGES = ["docs/a.md"]


def claude(store, k, data=GRADES, commit="abc1234", pr=878):
    G.save(store, G.save_claude(store, pr, k, commit, PAGES, data))


def guess(store, pr=878):
    G.save(store, G.save_guess(store, pr, GUESS))


def frances(store, values=("0.5", "0.2", "0.7", "0.6", "1"), note="", commit="def5678", pr=878):
    G.save(store, G.save_frances(store, pr, commit, list(values), note))


def gemini_round(store, k, example, pr=878):
    """A Gemini round as scripts/gemini_review/review.py saves it in sensible-docs#883."""
    record = G.load(store, pr)
    rounds = record.setdefault("gemini", {"rounds": [], "errors": []})["rounds"]
    rounds.append({"round": k, "rubric": G.RUBRIC, "reviewed_commit": "abc1234", "passed": example >= 0.7,
                   "grades": [{"q": q, "p": example if q == "example" else 0.8} for q, _ in G.QUESTIONS]})
    G.save(store, record)


def test_every_iteration_is_kept_with_its_commit(tmp_path):
    claude(tmp_path, 0)
    gemini_round(tmp_path, 1, 0.3)
    claude(tmp_path, 1, REGRADE, commit="bcd2345")
    its = G.load(tmp_path, 878)["claude"]["iterations"]
    assert [(it["iteration"], it["commit"], it["rubric"]) for it in its] == [(0, "abc1234", G.RUBRIC),
                                                                            (1, "bcd2345", G.RUBRIC)]
    assert its[0]["grades"][1] == {"q": "example", "p": 0.4, "why": "invented"}
    assert its[1]["grades"][1]["p"] == 0.6 and its[0]["at"] and its[1]["pages"] == PAGES


@pytest.mark.parametrize("k", [1, 0, 2])
def test_an_iteration_out_of_order_is_refused(tmp_path, k):
    if k != 1:
        claude(tmp_path, 0)
    with pytest.raises(SystemExit, match="next iteration is"):
        claude(tmp_path, k)


def test_iteration_0_after_a_gemini_round_isnt_blind(tmp_path):
    gemini_round(tmp_path, 1, 0.3)
    with pytest.raises(SystemExit, match="wouldn't be blind"):
        claude(tmp_path, 0)


def test_a_grade_needs_a_commit_hash(tmp_path):
    with pytest.raises(SystemExit, match="isn't a commit hash"):
        claude(tmp_path, 0, commit="HEAD")


def test_the_guess_goes_with_the_latest_iteration_once(tmp_path):
    with pytest.raises(SystemExit, match="first"):
        guess(tmp_path)
    claude(tmp_path, 0)
    claude(tmp_path, 1, REGRADE, commit="bcd2345")
    guess(tmp_path)
    its = G.load(tmp_path, 878)["claude"]["iterations"]
    assert "guess" not in its[0] and its[1]["guess"] == GUESS["guess"] and its[1]["guess_at"]
    with pytest.raises(SystemExit, match="already has a guess"):
        guess(tmp_path)


def test_the_guess_can_come_with_the_final_iteration(tmp_path):
    claude(tmp_path, 0, {**GRADES, **GUESS})
    assert G.load(tmp_path, 878)["claude"]["iterations"][0]["guess"] == GUESS["guess"]


def test_frances_grades_last_and_once(tmp_path):
    with pytest.raises(SystemExit, match="blind grades .* first"):
        frances(tmp_path)
    claude(tmp_path, 0)
    with pytest.raises(SystemExit, match="guess .* first"):
        frances(tmp_path)
    guess(tmp_path)
    frances(tmp_path, note="example felt made up")
    saved = G.load(tmp_path, 878)["frances"]
    assert (saved["commit"], saved["note"], saved["rubric"]) == ("def5678", "example felt made up", G.RUBRIC)
    with pytest.raises(SystemExit, match="her grades are kept"):
        frances(tmp_path)
    with pytest.raises(SystemExit, match="isn't blind"):
        claude(tmp_path, 1, REGRADE)
    with pytest.raises(SystemExit, match="isn't blind"):
        guess(tmp_path)


@pytest.mark.parametrize("data, match", [
    ({**GRADES, "guess": [0.5] * 4}, "expected 5"),
    ({**GRADES, "guess": [0.5, 0.5, 0.5, 0.5, 1.5]}, "between 0 and 1"),
    ({"grades": GRADES["grades"][:4] + [{"p": 0.5, "why": ""}]}, "why"),
])
def test_bad_claude_input_is_refused(tmp_path, data, match):
    with pytest.raises(SystemExit, match=match):
        claude(tmp_path, 0, data)


# --- records saved before iterations ----------------------------------------------------------------------

LEGACY = {"pr": 879, "rubric": "draft-grade-v2", "pages": PAGES,
          "claude": {"at": "2026-12-09T12:00:00+00:00", "grades": [{"q": q, "p": 0.5, "why": "w"} for q, _ in
                                                                    G.read_rubric()[2]],
                     "guess": [0.6] * 5}}


def legacy(store, **extra):
    record = json.loads(json.dumps({**LEGACY, **extra}))
    G.save(store, record)
    return record


def test_an_old_record_reads_as_iteration_0(tmp_path):
    legacy(tmp_path)
    (it,) = G.iterations(G.load(tmp_path, 879))
    assert (it["iteration"], it["commit"], it["rubric"], it["guess"]) == (0, None, "draft-grade-v2", [0.6] * 5)


def test_an_old_record_keeps_its_grade_as_iteration_0_when_claude_grades_again(tmp_path):
    legacy(tmp_path)
    claude(tmp_path, 1, REGRADE, commit="bcd2345", pr=879)
    its = G.load(tmp_path, 879)["claude"]["iterations"]
    assert [it["iteration"] for it in its] == [0, 1]
    assert its[0]["grades"] == LEGACY["claude"]["grades"] and its[0]["guess"] == [0.6] * 5


def test_an_old_record_frances_graded_lists_its_deltas(tmp_path):
    legacy(tmp_path, frances={"at": "x", "rubric": "draft-grade-v2", "grades": [0.7] * 5, "note": ""})
    rows = G.rows(tmp_path)
    assert {(r[3], r[4]) for r in rows} == {("claude", 0), ("guess", 0)}
    assert rows[0][5:8] == (0.5, 0.7, 0.2) and rows[0][1] == "main"


# --- list -------------------------------------------------------------------------------------------------

def full_loop(store):
    claude(store, 0)
    gemini_round(store, 1, 0.3)
    claude(store, 1, REGRADE, commit="bcd2345")
    gemini_round(store, 2, 0.8)
    guess(store)
    frances(store)


def test_list_shows_nothing_until_frances_grades(tmp_path):
    claude(tmp_path, 0)
    gemini_round(tmp_path, 1, 0.3)
    guess(tmp_path)
    assert G.rows(tmp_path) == []


def test_list_shows_every_iteration_round_and_the_guess_against_frances(tmp_path):
    full_loop(tmp_path)
    example = [r for r in G.rows(tmp_path) if r[2] == "example"]
    assert [(r[3], r[4], r[5], r[7]) for r in example] == [
        ("claude", 0, 0.4, -0.2), ("claude", 1, 0.6, -0.4), ("gemini", 1, 0.3, -0.1), ("gemini", 2, 0.8, -0.6),
        ("guess", 1, 0.3, -0.1)]
    assert all(r[6] == 0.2 and r[8] is False and r[9] is True for r in example)
    assert len(G.rows(tmp_path)) == 5 * 5
    assert next(r for r in G.rows(tmp_path) if r[2] == "size")[8] is True  # 1 passes the 0.7 threshold


def test_grades_under_different_rubric_versions_are_flagged(tmp_path):
    claude(tmp_path, 0)
    record = G.load(tmp_path, 878)
    record["claude"]["iterations"][0]["rubric"] = "draft-grade-v0"
    G.save(tmp_path, record)
    guess(tmp_path)
    frances(tmp_path)
    assert {r[3]: r[9] for r in G.rows(tmp_path)} == {"claude": False, "guess": False}


def test_the_cli_runs_the_loop_and_prints_no_grade_until_frances_grades(tmp_path):
    env = {"DOCS_EFFORT_DIR": str(tmp_path / "private" / "docs-effort"), "PATH": "/usr/bin:/bin"}

    def run(*args, stdin=None):
        out = subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True,
                             env=env)
        assert out.returncode == 0, out.stderr
        return out.stdout + out.stderr

    printed = run("claude", "878", "--iteration", "0", "--commit", "abc1234", "docs/a.md", stdin=json.dumps(GRADES))
    assert "Saving to the main run" in printed
    printed += run("guess", "878", stdin=json.dumps(GUESS))
    printed += run("list")
    assert "0.4" not in printed and "0.3" not in printed and "878\t" not in printed
    run("frances", "878", "--commit", "def5678", "0.5", "0.2", "0.7", "0.6", "1", "made", "up")
    listed = run("list")
    assert "878\tmain\texample\tclaude\t0\t0.4\t0.2\t-0.2\tFalse\tTrue" in listed
    assert G.HEADER == tuple(listed.splitlines()[1].split("\t"))


def test_store_sits_next_to_effort_records(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCS_EFFORT_DIR", str(tmp_path / "private" / "docs-effort"))
    assert G.store_dir() == tmp_path / "private" / "draft-grades"


def test_rubric_names_a_pass_threshold():
    assert G.THRESHOLD == 0.7


# --- experiment runs --------------------------------------------------------------------------------------

RUN = "no-gemini"
NOTE = "does Gemini's review help the draft?"
MARKED = G.runs.Run(RUN, NOTE, ["step 7: control"], "marker")


def run_claude(store, k, data=GRADES, commit="abc1234", pr=878, run=MARKED):
    G.save(store, G.save_claude(store, pr, k, commit, PAGES, data, run))


def run_loop(store, run=MARKED, values=("0.6", "0.3", "0.7", "0.6", "0.9")):
    run_claude(store, 0, run=run)
    G.save(store, G.save_guess(store, 878, GUESS, run))
    G.save(store, G.save_frances(store, 878, "def5678", list(values), "", run))


def test_a_run_saves_apart_and_leaves_the_main_record_byte_for_byte(tmp_path):
    full_loop(tmp_path)
    main = G.record_path(tmp_path, 878)
    before = main.read_bytes()
    run_loop(tmp_path)
    assert main.read_bytes() == before
    record = json.loads((tmp_path / "records" / "runs" / RUN / "pr-878.json").read_text())
    assert record["run"]["label"] == RUN and record["run"]["note"] == NOTE
    assert record["run"]["skipped"] == ["step 7: control"] and "frances" in record
    assert "run" not in json.loads(before)


def test_nothing_is_refused_across_runs(tmp_path):
    full_loop(tmp_path)  # the main run is done: Gemini reviewed it and Frances graded it
    run_claude(tmp_path, 0)  # so iteration 0 would be refused in the main run, but not in a new run
    run_claude(tmp_path, 0, run="other")
    assert [it["iteration"] for it in G.iterations(G.load(tmp_path, 878, RUN))] == [0]


def test_every_refusal_applies_within_a_run(tmp_path):
    with pytest.raises(SystemExit, match="in run `no-gemini`'s next iteration is 0, not 1"):
        G.save_claude(tmp_path, 878, 1, "abc1234", PAGES, GRADES, MARKED)
    run_claude(tmp_path, 0)
    with pytest.raises(SystemExit, match="in run `no-gemini`'s next iteration is 1"):
        run_claude(tmp_path, 0)
    with pytest.raises(SystemExit, match="guess of Frances's grades for #878 in run `no-gemini`"):
        G.save_frances(tmp_path, 878, "def5678", ["0.5"] * 5, "", MARKED)
    G.save(tmp_path, G.save_guess(tmp_path, 878, GUESS, MARKED))
    G.save(tmp_path, G.save_frances(tmp_path, 878, "def5678", ["0.5"] * 5, "", MARKED))
    with pytest.raises(SystemExit, match="Frances already graded #878 in run `no-gemini`"):
        G.save_frances(tmp_path, 878, "def5678", ["0.5"] * 5, "", MARKED)
    with pytest.raises(SystemExit, match="isn't blind"):
        run_claude(tmp_path, 1)
    assert not G.record_path(tmp_path, 878).exists()  # the main run was never touched


def test_iteration_0_of_a_run_is_blind_to_its_own_gemini_rounds_only(tmp_path):
    gemini_round(tmp_path, 1, 0.3)  # the main run's review doesn't make a run's iteration 0 unblind
    run_claude(tmp_path, 0, run="second")
    G.save(tmp_path, {"pr": 878, "rubric": G.RUBRIC, "run": {"label": "first", "started": "x", "note": NOTE,
                                                             "skipped": []},
                      "gemini": {"rounds": [{"round": 1, "grades": []}]}})
    with pytest.raises(SystemExit, match="Gemini already reviewed #878 in run `first`"):
        G.save_claude(tmp_path, 878, 0, "abc1234", PAGES, GRADES, "first")


def test_a_run_keeps_its_note(tmp_path):
    with pytest.raises(SystemExit, match="save Claude's grades of #878 in run `no-gemini` first"):
        G.save_guess(tmp_path, 878, GUESS, MARKED)  # a guess can't start a run's record
    run_claude(tmp_path, 0)
    with pytest.raises(SystemExit, match="started with the note"):
        G.save_claude(tmp_path, 878, 1, "bcd2345", PAGES, REGRADE, G.runs.Run(RUN, "something else"))


def test_list_shows_the_run_and_filters_by_it(tmp_path):
    full_loop(tmp_path)
    run_loop(tmp_path)
    claude(tmp_path, 0, pr=879)
    run_claude(tmp_path, 0, pr=880, run="hidden-run")  # Frances hasn't graded it, so it doesn't show
    rows = G.rows(tmp_path)
    assert {(r[0], r[1]) for r in rows} == {(878, "main"), (878, RUN)}
    assert {r[1] for r in G.rows(tmp_path, [RUN])} == {RUN}
    assert {r[1] for r in G.rows(tmp_path, ["main"])} == {"main"}
    assert G.rows(tmp_path, ["hidden-run"]) == []
    mine = [r for r in G.rows(tmp_path, [RUN]) if r[2] == "example"]
    assert [(r[3], r[4], r[5], r[6]) for r in mine] == [("claude", 0, 0.4, 0.3), ("guess", 0, 0.3, 0.3)]


def test_compare_sets_runs_side_by_side(tmp_path):
    full_loop(tmp_path)
    run_loop(tmp_path)
    out = G.compare(tmp_path, 878, [None, RUN])
    lines = out.splitlines()
    assert lines[0] == f"#878: run main against run {RUN}"
    assert any(line.startswith(f"{RUN}\t") and NOTE in line and "step 7: control" in line and line.endswith("yes")
               for line in lines)
    assert "question\tgrader\tn\tmain\tno-gemini" in lines
    assert "example\tfrances\t–\t0.2\t0.3" in lines
    assert "example\tclaude\t0\t0.4\t0.4" in lines
    assert "example\tclaude\t1\t0.6\t–" in lines
    assert "example\tgemini\t2\t0.8\t–" in lines
    assert "example\tguess\t–\t0.3\t0.3" in lines  # one guess per run, whichever iteration it came with
    assert "example\tclaude-final\t–\t0.6\t0.4" in lines  # each run's last iteration, lined up
    assert len([l for l in lines if l.startswith("example\t")]) == 7


def test_compare_hides_every_grade_of_a_run_frances_hasnt_graded(tmp_path):
    full_loop(tmp_path)
    run_claude(tmp_path, 0)
    G.save(tmp_path, G.save_guess(tmp_path, 878, GUESS, MARKED))
    out = G.compare(tmp_path, 878, [None, RUN])
    assert "no, so its grades stay hidden" in out
    run_rows = [l.split("\t") for l in out.splitlines() if l.startswith(("example\t", "size\t"))]
    assert run_rows and all(r[4] == "hidden" for r in run_rows)
    assert "example\tfrances\t–\t0.2\thidden" in out
    assert "0.4\t0.4" not in out
    hidden_only = G.compare(tmp_path, 878, [RUN, "missing-run"])
    assert "no record" in hidden_only and "0.4" not in hidden_only and "0.3" not in hidden_only.split("pass threshold")[1]


GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def marked_worktree(tmp_path, label=RUN, docs_pr=878):
    """A git worktree on an experiment branch, holding the marker the experiment-run skill commits."""
    wt = tmp_path / "wt"
    wt.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(wt), *a], check=True, capture_output=True, env={**GIT_ENV,
                                                                                                    "PATH": "/usr/bin:/bin"})
    git("init", "-q", "-b", f"docs-run-{label}")
    (wt / ".claude").mkdir()
    (wt / ".claude/experiment-run.json").write_text(json.dumps(
        {"label": label, "docs_pr": docs_pr, "branch": f"docs-run-{label}", "note": NOTE,
         "skipped": ["step 7: control"]}))
    git("add", ".")
    git("commit", "-qm", "Start the experiment")
    return wt


def test_the_cli_takes_the_run_from_the_worktree(tmp_path):
    env = {"DOCS_EFFORT_DIR": str(tmp_path / "private" / "docs-effort"), "PATH": "/usr/bin:/bin"}
    wt = marked_worktree(tmp_path)
    plain = tmp_path / "plain"
    plain.mkdir()

    def run(*args, stdin=None, cwd=wt, ok=True):
        out = subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True,
                             env=env, cwd=cwd)
        assert (out.returncode == 0) == ok, out.stderr
        return out.stdout + out.stderr

    store = tmp_path / "private" / "draft-grades"
    printed = run("claude", "878", "--iteration", "0", "--commit", "abc1234", "docs/a.md", stdin=json.dumps(GRADES))
    assert f"Saving to run `no-gemini` ({wt / '.claude/experiment-run.json'})." in printed
    assert "in run `no-gemini`" in printed and "0.4" not in printed
    printed += run("guess", "878", stdin=json.dumps(GUESS))
    printed += run("compare", "878")  # the main run against the worktree's run
    assert "0.4" not in printed and "0.3" not in printed.split("pass threshold")[-1]
    refused = run("frances", "878", "--run", "other", "--commit", "def5678", "0.5", "0.2", "0.7", "0.6", "1", ok=False)
    assert "--run says run `other`" in refused and "says run `no-gemini`" in refused
    assert "docs #878, not #879" in run("guess", "879", stdin=json.dumps(GUESS), ok=False)
    run("frances", "878", "--commit", "def5678", "0.5", "0.2", "0.7", "0.6", "1")
    record = json.loads((store / "records" / "runs" / RUN / "pr-878.json").read_text())
    assert record["run"]["note"] == NOTE and record["run"]["skipped"] == ["step 7: control"]
    assert not (store / "records" / "pr-878.json").exists() and not (store / "records" / "runs" / "other").exists()
    listed = run("list", "--run", RUN, cwd=plain)  # list and compare work from anywhere with --run
    assert f"878\t{RUN}\texample\tclaude\t0\t0.4\t0.2" in listed
    assert "878\tmain" not in run("list", "--run", "main", cwd=plain)
    assert "example\tclaude\t0\tno record\t0.4" in run("compare", "878", "--run", RUN, cwd=plain)
    assert "pass --run" in run("compare", "878", cwd=plain, ok=False)
    printed = run("claude", "878", "--iteration", "0", "--commit", "abc1234", "docs/a.md", stdin=json.dumps(GRADES),
                  cwd=plain)  # outside the worktree, the main run
    assert "Saving to the main run" in printed
    assert (store / "records" / "pr-878.json").is_file()
    assert "isn't a run label" in run("claude", "878", "--run", "Bad", "--iteration", "0", "--commit", "abc1234",
                                      "docs/a.md", stdin=json.dumps(GRADES), cwd=plain, ok=False)
