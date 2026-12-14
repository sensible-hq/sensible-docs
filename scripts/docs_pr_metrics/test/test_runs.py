import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runs  # noqa: E402

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
NOTE = "does Gemini's review help the draft?"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV}).stdout


def repo(path: Path, branch: str = "docs-branch") -> Path:
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", branch)
    (path / "README.md").write_text("x\n")
    git(path, "add", ".")
    git(path, "commit", "-qm", "base")
    return path


def mark(root: Path, label="no-gemini", docs_pr=878, branch=None, note=NOTE, skipped=("step 7: control",)) -> Path:
    """An experiment marker, as the experiment-run skill writes it."""
    path = root / runs.MARKER
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"label": label, "docs_pr": docs_pr, "note": note, "skipped": list(skipped),
            "branch": branch or git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()}
    path.write_text(json.dumps(data))
    return path


@pytest.mark.parametrize("label", ["no-gemini", "a", "run2", "x" * 40])
def test_a_slug_is_a_label(label):
    assert runs.check_label(label) == label


@pytest.mark.parametrize("label", ["No-Gemini", "no_gemini", "-a", "a-", "a--b", "../x", "a/b", "a b", "x" * 41, ""])
def test_anything_but_a_slug_is_refused(label):
    with pytest.raises(runs.RunError, match="isn't a run label"):
        runs.check_label(label)


# --- the run from the worktree ----------------------------------------------------------------------------

def test_the_marker_sets_the_run(tmp_path):
    root = repo(tmp_path / "wt")
    mark(root)
    (root / "docs").mkdir()
    run = runs.resolve(None, root / "docs", 878)  # from a folder inside the worktree
    assert run.label == "no-gemini" and run.note == NOTE and run.skipped == ["step 7: control"]
    assert run.source == str(root / runs.MARKER)
    assert runs.saving_line(run) == f"Saving to run `no-gemini` ({root / runs.MARKER})."


def test_no_marker_means_the_main_run(tmp_path):
    root = repo(tmp_path / "wt")
    run = runs.resolve(None, root, 878)
    assert run.label is None and run.skipped == []
    assert runs.saving_line(run) == f"Saving to the main run (no experiment marker in {root})."
    assert runs.resolve(None, tmp_path / "not-git").label is None


def test_the_flag_overrides_where_there_is_no_marker(tmp_path):
    root = repo(tmp_path / "wt")
    run = runs.resolve("no-gemini", root, 878)
    assert run.label == "no-gemini" and run.source == "--run" and run.note == ""
    assert runs.saving_line(run) == "Saving to run `no-gemini` (--run)."
    assert runs.resolve("main", root).label is None
    assert runs.resolve("no-gemini", None).label == "no-gemini"
    with pytest.raises(runs.RunError, match="isn't a run label"):
        runs.resolve("Bad Label", root)


def test_the_flag_that_agrees_with_the_marker_keeps_its_note(tmp_path):
    root = repo(tmp_path / "wt")
    mark(root)
    run = runs.resolve("no-gemini", root, 878)
    assert run.label == "no-gemini" and run.note == NOTE


@pytest.mark.parametrize("flag", ["other", "main"])
def test_a_flag_and_a_marker_that_disagree_are_refused(tmp_path, flag):
    root = repo(tmp_path / "wt")
    mark(root)
    with pytest.raises(runs.RunError, match="disagree|says run `no-gemini`"):
        runs.resolve(flag, root, 878)


def test_a_marker_for_another_pr_is_refused(tmp_path):
    root = repo(tmp_path / "wt")
    mark(root)
    with pytest.raises(runs.RunError, match="docs #878, not #879"):
        runs.resolve(None, root, 879)


def test_a_marker_on_another_branch_is_refused(tmp_path):
    """A marker merged into another branch by mistake can't send that branch's saves to the run."""
    root = repo(tmp_path / "wt")
    mark(root, branch="docs-branch-run-no-gemini")
    with pytest.raises(runs.RunError, match="never leaves its experiment branch"):
        runs.resolve(None, root, 878)


@pytest.mark.parametrize("text,match", [("not json", "isn't JSON"), ("[]", "isn't a JSON object"),
                                        ('{"label": "Bad"}', "isn't a run label"),
                                        ('{"label": "a", "docs_pr": 1, "branch": "b"}', "needs `label`"),
                                        ('{"label": "a", "docs_pr": 1, "branch": "docs-branch", "note": "n", '
                                         '"skipped": "step 7"}', "is a list")])
def test_a_bad_marker_is_refused(tmp_path, text, match):
    root = repo(tmp_path / "wt")
    (root / runs.MARKER).parent.mkdir(parents=True)
    (root / runs.MARKER).write_text(text)
    with pytest.raises(runs.RunError, match=match):
        runs.resolve(None, root)


# --- records ----------------------------------------------------------------------------------------------

def test_the_main_run_keeps_its_path_and_a_run_gets_a_folder(tmp_path):
    assert runs.record_path(tmp_path, 878, None) == tmp_path / "records" / "pr-878.json"
    assert runs.record_path(tmp_path, 878, "no-gemini") == tmp_path / "records" / "runs" / "no-gemini" / "pr-878.json"


def test_all_records_lists_the_main_run_first_and_skips_stray_folders(tmp_path):
    for rel in ("records/pr-2.json", "records/pr-1.json", "records/runs/b/pr-1.json", "records/runs/a/pr-3.json",
                "records/runs/Not_A_Label/pr-9.json"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("{}")
    assert [(label, p.name) for label, p in runs.all_records(tmp_path)] == [
        (None, "pr-1.json"), (None, "pr-2.json"), ("a", "pr-3.json"), ("b", "pr-1.json")]
    assert runs.all_records(tmp_path / "missing") == []


def test_a_run_starts_with_the_markers_note_and_skips():
    run = runs.Run("no-gemini", NOTE, ["step 7: control"], "marker")
    record = runs.stamp({}, run, 878)
    assert record["run"]["label"] == "no-gemini" and record["run"]["started"]
    assert record["run"]["note"] == NOTE and record["run"]["skipped"] == ["step 7: control"]


def test_a_run_keeps_its_note_and_only_adds_skips():
    record = runs.stamp({}, runs.Run("r", "note", ["step 7: control"]), 1)
    started = record["run"]["started"]
    runs.stamp(record, "r", 1)  # from --run alone: no note, no skips
    runs.stamp(record, runs.Run("r", "note", ["step 7: control", "vale: control"]), 1)
    assert record["run"] == {"label": "r", "started": started, "note": "note",
                             "skipped": ["step 7: control", "vale: control"]}
    with pytest.raises(runs.RunError, match="started with the note"):
        runs.stamp(record, runs.Run("r", "a new note"), 1)
    with pytest.raises(runs.RunError, match="not `s`'s"):
        runs.stamp(record, "s", 1)


def test_a_run_started_by_the_flag_takes_the_markers_note_later():
    record = runs.stamp({}, "r", 1)
    assert record["run"]["note"] == ""
    runs.stamp(record, runs.Run("r", "note", ["vale: control"]), 1)
    assert record["run"]["note"] == "note" and record["run"]["skipped"] == ["vale: control"]


def test_the_main_run_gets_no_run_object():
    assert runs.stamp({"pr": 1}, None, 1) == {"pr": 1}
    assert runs.stamp({"pr": 1}, runs.Run(), 1) == {"pr": 1}


def test_commit_messages_name_the_run():
    assert runs.commit_message(878, None, "effort report") == "#878: effort report"
    assert runs.commit_message(878, "no-gemini", "effort report") == "#878 (run no-gemini): effort report"


def test_a_list_filter_takes_main_and_labels():
    assert runs.filter_names(None) is None
    assert runs.filter_names(["main", "a"]) == ["main", "a"]
    assert runs.wanted(None, ["main"]) and not runs.wanted("a", ["main"]) and runs.wanted("a", None)
    with pytest.raises(runs.RunError):
        runs.filter_names(["A"])


def test_a_save_to_the_main_run_names_a_run_of_the_same_pr_in_another_worktree(tmp_path):
    root = repo(tmp_path / "main")
    git(root, "worktree", "add", "-q", str(tmp_path / "run"), "-b", "docs-branch-run-no-gemini")
    mark(tmp_path / "run")
    run = runs.resolve(None, root, 878)
    assert run.label is None
    line = runs.saving_line(run, 878)
    assert line.startswith("Saving to the main run (no experiment marker in ")
    assert f"{tmp_path / 'run'} holds run `no-gemini` of #878; save from there to save to it." in line
    assert "holds run" not in runs.saving_line(run, 879)
    assert "holds run" not in runs.saving_line(runs.resolve(None, tmp_path / "run", 878), 878)
