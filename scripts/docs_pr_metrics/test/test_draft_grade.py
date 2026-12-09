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
    assert {(r[2], r[3]) for r in rows} == {("claude", 0), ("guess", 0)}
    assert rows[0][4:7] == (0.5, 0.7, 0.2)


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
    example = [r for r in G.rows(tmp_path) if r[1] == "example"]
    assert [(r[2], r[3], r[4], r[6]) for r in example] == [
        ("claude", 0, 0.4, -0.2), ("claude", 1, 0.6, -0.4), ("gemini", 1, 0.3, -0.1), ("gemini", 2, 0.8, -0.6),
        ("guess", 1, 0.3, -0.1)]
    assert all(r[5] == 0.2 and r[7] is False and r[8] is True for r in example)
    assert len(G.rows(tmp_path)) == 5 * 5
    assert next(r for r in G.rows(tmp_path) if r[1] == "size")[7] is True  # 1 passes the 0.7 threshold


def test_grades_under_different_rubric_versions_are_flagged(tmp_path):
    claude(tmp_path, 0)
    record = G.load(tmp_path, 878)
    record["claude"]["iterations"][0]["rubric"] = "draft-grade-v0"
    G.save(tmp_path, record)
    guess(tmp_path)
    frances(tmp_path)
    assert {r[2]: r[8] for r in G.rows(tmp_path)} == {"claude": False, "guess": False}


def test_the_cli_runs_the_loop_and_prints_no_grade_until_frances_grades(tmp_path):
    env = {"DOCS_EFFORT_DIR": str(tmp_path / "private" / "docs-effort"), "PATH": "/usr/bin:/bin"}

    def run(*args, stdin=None):
        out = subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True,
                             env=env)
        assert out.returncode == 0, out.stderr
        return out.stdout + out.stderr

    printed = run("claude", "878", "--iteration", "0", "--commit", "abc1234", "docs/a.md", stdin=json.dumps(GRADES))
    printed += run("guess", "878", stdin=json.dumps(GUESS))
    printed += run("list")
    assert "0.4" not in printed and "0.3" not in printed and "878\t" not in printed
    run("frances", "878", "--commit", "def5678", "0.5", "0.2", "0.7", "0.6", "1", "made", "up")
    listed = run("list")
    assert "878\texample\tclaude\t0\t0.4\t0.2\t-0.2\tFalse\tTrue" in listed
    assert G.HEADER == tuple(listed.splitlines()[1].split("\t"))


def test_store_sits_next_to_effort_records(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCS_EFFORT_DIR", str(tmp_path / "private" / "docs-effort"))
    assert G.store_dir() == tmp_path / "private" / "draft-grades"


def test_rubric_names_a_pass_threshold():
    assert G.THRESHOLD == 0.7
