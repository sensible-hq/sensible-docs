import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import draft_grade as G  # noqa: E402

CLAUDE = {
    "grades": [{"p": 0.8, "why": "fits"}, {"p": 0.4, "why": "invented"}, {"p": 0.7, "why": "ok"},
               {"p": 0.6, "why": "one gap"}, {"p": 0.9, "why": "short"}],
    "guess": [0.7, 0.3, 0.6, 0.5, 0.8],
}


def test_claude_then_frances_gives_deltas(tmp_path):
    G.save(tmp_path, G.save_claude(tmp_path, 878, ["docs/a.md"], CLAUDE))
    assert G.rows(tmp_path) == []  # hidden until Frances grades
    G.save(tmp_path, G.save_frances(tmp_path, 878, ["0.5", "0.2", "0.7", "0.6", "1"], "example felt made up"))
    rows = G.rows(tmp_path)
    assert len(rows) == 5
    assert rows[1] == (878, "example", 0.4, 0.3, 0.2, -0.2, -0.1, False, True)
    assert rows[4][7] is True  # 1 passes the 0.7 threshold
    assert G.load(tmp_path, 878)["frances"]["note"] == "example felt made up"


def test_frances_first_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="first"):
        G.save_frances(tmp_path, 878, ["0.5"] * 5, "")


def test_claude_after_frances_is_refused(tmp_path):
    G.save(tmp_path, G.save_claude(tmp_path, 878, ["docs/a.md"], CLAUDE))
    G.save(tmp_path, G.save_frances(tmp_path, 878, ["0.5"] * 5, ""))
    with pytest.raises(SystemExit, match="blind"):
        G.save_claude(tmp_path, 878, ["docs/a.md"], CLAUDE)


@pytest.mark.parametrize("data, match", [
    ({**CLAUDE, "guess": [0.5] * 4}, "expected 5"),
    ({**CLAUDE, "guess": [0.5, 0.5, 0.5, 0.5, 1.5]}, "between 0 and 1"),
    ({**CLAUDE, "grades": CLAUDE["grades"][:4] + [{"p": 0.5, "why": ""}]}, "why"),
])
def test_bad_claude_input_is_refused(tmp_path, data, match):
    with pytest.raises(SystemExit, match=match):
        G.save_claude(tmp_path, 878, ["docs/a.md"], data)


def test_store_sits_next_to_effort_records(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCS_EFFORT_DIR", str(tmp_path / "private" / "docs-effort"))
    assert G.store_dir() == tmp_path / "private" / "draft-grades"


def test_rubric_names_a_pass_threshold():
    assert G.THRESHOLD == 0.7


def test_grades_under_different_rubric_versions_are_flagged(tmp_path):
    G.save(tmp_path, G.save_claude(tmp_path, 878, ["docs/a.md"], CLAUDE))
    record = G.load(tmp_path, 878)
    record["claude"]["rubric"] = "draft-grade-v0"
    G.save(tmp_path, record)
    G.save(tmp_path, G.save_frances(tmp_path, 878, ["0.5"] * 5, ""))
    assert all(row[8] is False for row in G.rows(tmp_path))
