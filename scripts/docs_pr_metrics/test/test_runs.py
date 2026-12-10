import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runs  # noqa: E402


@pytest.mark.parametrize("label", ["no-gemini", "a", "run2", "x" * 40])
def test_a_slug_is_a_label(label):
    assert runs.check_label(label) == label


@pytest.mark.parametrize("label", ["No-Gemini", "no_gemini", "-a", "a-", "a--b", "../x", "a/b", "a b", "x" * 41, ""])
def test_anything_but_a_slug_is_refused(label):
    with pytest.raises(runs.RunError, match="isn't a run label"):
        runs.check_label(label)


def test_the_flag_wins_over_the_environment():
    env = {runs.ENV: "from-env"}
    assert runs.resolve("from-flag", env) == "from-flag"
    assert runs.resolve(None, env) == "from-env"
    assert runs.resolve(None, {}) is None


def test_main_or_nothing_is_the_main_run():
    assert runs.resolve("main", {runs.ENV: "from-env"}) is None
    assert runs.resolve(None, {runs.ENV: "main"}) is None
    assert runs.resolve(None, {runs.ENV: " "}) is None
    with pytest.raises(runs.RunError):
        runs.resolve(None, {runs.ENV: "Bad Label"})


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


def test_a_run_starts_with_a_note_and_its_skips():
    with pytest.raises(runs.RunError, match="--run-note"):
        runs.stamp({}, "no-gemini", None, ["step 7: control"], 878)
    record = runs.stamp({}, "no-gemini", "does the review help?", ["step 7: control", " "], 878)
    assert record["run"]["label"] == "no-gemini" and record["run"]["started"]
    assert record["run"]["note"] == "does the review help?" and record["run"]["skipped"] == ["step 7: control"]


def test_a_run_keeps_its_note_and_only_adds_skips():
    record = runs.stamp({}, "r", "note", ["step 7: control"], 1)
    started = record["run"]["started"]
    runs.stamp(record, "r", None, None, 1)
    runs.stamp(record, "r", "note", ["step 7: control", "vale: control"], 1)
    assert record["run"] == {"label": "r", "started": started, "note": "note",
                             "skipped": ["step 7: control", "vale: control"]}
    with pytest.raises(runs.RunError, match="another note"):
        runs.stamp(record, "r", "a new note", None, 1)
    with pytest.raises(runs.RunError, match="not `s`'s"):
        runs.stamp(record, "s", None, None, 1)


def test_the_main_run_gets_no_run_object_and_refuses_a_note():
    assert runs.stamp({"pr": 1}, None, None, [], 1) == {"pr": 1}
    with pytest.raises(runs.RunError, match="--run <label>"):
        runs.stamp({}, None, "note", [], 1)


def test_commit_messages_name_the_run():
    assert runs.commit_message(878, None, "effort report") == "#878: effort report"
    assert runs.commit_message(878, "no-gemini", "effort report") == "#878 (run no-gemini): effort report"


def test_a_list_filter_takes_main_and_labels():
    assert runs.filter_names(None) is None
    assert runs.filter_names(["main", "a"]) == ["main", "a"]
    assert runs.wanted(None, ["main"]) and not runs.wanted("a", ["main"]) and runs.wanted("a", None)
    with pytest.raises(runs.RunError):
        runs.filter_names(["A"])
