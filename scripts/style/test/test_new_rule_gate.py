"""Tests for new_rule_gate.py: which rules count as new, and what blocks them. Offline: the Jev layers are
stubbed, because pair and skill checks are tested in test_overlap.py and test_skill_rules.py."""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import check_overlap  # noqa: E402
import new_rule_gate as gate  # noqa: E402


def base_without(*ids):
    registry = gate.load_registry()
    return {"ids": {r["id"] for r in registry} - set(ids),
            "vale": {v for r in registry for v in (r.get("enforced_by") or {}).get("vale") or []},
            "specs": {s for r in registry for s in (r.get("enforced_by") or {}).get("judgment") or []}}


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr(gate, "pair_problems", lambda ids: {i: [] for i in ids})
    monkeypatch.setattr(gate, "skill_problems", lambda registry, ids: {i: [] for i in ids})


def test_nothing_new_passes(monkeypatch, offline):
    monkeypatch.setattr(gate, "base_state", lambda base: base_without())
    assert gate.run("base") == {}


def test_a_new_vale_rule_or_spec_counts_as_new():
    registry = [{"id": "a", "enforced_by": {"vale": ["Sensible.New"]}}, {"id": "b", "enforced_by": {"judgment": ["style-rules/judgment/b.yaml"]}},
                {"id": "c", "enforced_by": {"vale": ["Google.Passive"]}}]
    base = {"ids": {"a", "b", "c"}, "vale": set(), "specs": set()}
    assert [r["id"] for r in gate.new_rules(registry, base)] == ["a", "b"]


def test_registered_rules_pass_as_new(monkeypatch, offline):
    """A registered prose rule and a calibrated judgment rule have everything the gate asks for."""
    monkeypatch.setattr(gate, "base_state", lambda base: base_without("sensible-jump-links", "sensible-opening-sentence"))
    assert gate.run("base") == {"sensible-jump-links": [], "sensible-opening-sentence": []}


def test_a_prose_rule_with_nowhere_stated_is_blocked(monkeypatch, offline):
    base = base_without()
    registry = gate.load_registry() + [{"id": "sensible-test-new", "statement": "Write headings in sentence case.",
                                        "kind": "prose", "scope": "general", "applies": ["heading"]}]
    monkeypatch.setattr(gate, "load_registry", lambda: registry)
    monkeypatch.setattr(gate, "base_state", lambda b: base)
    monkeypatch.setattr(gate.check_registry, "check", lambda reg: [])
    assert any("stated_in" in p for p in gate.run("base")["sensible-test-new"])


def test_an_open_pair_blocks_both_new_rules(monkeypatch):
    a = {"id": "rule-a", "statement": "Don't use em dashes in prose.", "applies": ["prose"]}
    b = {"id": "rule-b", "statement": "Use an em dash between a term and its definition.", "applies": ["prose"]}
    monkeypatch.setattr(check_overlap, "load_rules", lambda only=None: [a, b])
    monkeypatch.setattr(check_overlap, "load_settled", lambda by_id, known=None: ({}, []))
    monkeypatch.setattr(check_overlap, "fixture_findings", lambda by_id: [])
    monkeypatch.setattr(check_overlap, "jev_findings", lambda by_id, cache_path=None, involving=None:
                        [("rule-a", "rule-b", "contradiction", "Jev 0.90 (0.90 / 0.90)")])
    out = gate.pair_problems({"rule-a", "rule-b"})
    assert len(out["rule-a"]) == 1 and "contradiction with rule-b" in out["rule-a"][0] and "overlaps.yaml" in out["rule-a"][0]
    assert "contradiction with rule-a" in out["rule-b"][0]


def test_jev_unavailable_blocks_instead_of_passing(monkeypatch):
    monkeypatch.setattr(check_overlap, "fixture_findings", lambda by_id: [])

    def unavailable(*a, **k):
        raise gate.jev.JevUnavailable("TYPESAFE_API_KEY isn't set")
    monkeypatch.setattr(check_overlap, "jev_findings", unavailable)
    out = gate.pair_problems({"sensible-jump-links"})
    assert any("couldn't ask Jev" in p for p in out["sensible-jump-links"])


def test_skill_findings_block_the_rule(monkeypatch):
    import skill_rules
    findings = [{"rule": "r", "file": "f.md", "line": 3, "heading": "H", "kind": "restates", "p": 0.9, "ok": False},
                {"rule": "r", "file": "g.md", "line": 1, "heading": "H", "kind": "restates", "p": 0.9, "ok": True}]
    monkeypatch.setattr(skill_rules, "scan", lambda paths, registry, only: {"findings": findings, "problems": [], "sections": 2})
    out = gate.skill_problems([], {"r", "s"})
    assert out["s"] == [] and len(out["r"]) == 1 and "f.md:3" in out["r"][0]


def test_partial_jev_run_keeps_the_rest_of_the_cache(monkeypatch, tmp_path):
    a = {"id": "rule-a", "statement": "Don't use em dashes.", "applies": ["prose"]}
    b = {"id": "rule-b", "statement": "Name who acts.", "applies": ["prose"]}
    c = {"id": "rule-c", "statement": "Use the glossary's terms.", "applies": ["prose"]}
    cache = tmp_path / "c.json"
    cache.write_text('{"unrelated": {"same": 0.1, "conflict": 0.1}}')
    monkeypatch.setattr(check_overlap, "ask", lambda f, s: {"same": 0.1, "conflict": 0.1})
    stats = {}
    check_overlap.jev_findings({r["id"]: r for r in (a, b, c)}, cache_path=cache, stats=stats, involving={"rule-a"})
    assert stats["pairs"] == 2 and "unrelated" in cache.read_text()
