"""Tests for rule_hygiene.py: offline, from recorded Jev answers and Vale."""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import rule_hygiene as rh  # noqa: E402


def spec(rid, criteria, violation, examples=None):
    return {"id": rid, "check": {"question": {"ask": "?", "criteria": criteria}, "verdicts": {"violation": violation}},
            "examples": examples or {}}


def test_catalog_flags_one_name_with_two_meanings_and_copied_cases():
    specs = {"a": spec("a", {"bad": "x", "other": "none of these"}, ["bad"], {"fail": "Please note that it works."}),
             "b": spec("b", {"bad": "something else", "other": "none of these"}, ["bad"])}
    labels = {"a": [{"text": "Please note that it works.", "expected": "bad"}, {"text": "A fresh sentence here.", "expected": "bad"}]}
    out = rh.catalog(specs, labels)
    assert len(out["problems"]) == 1 and "'bad'" in out["problems"][0]
    assert out["copied"] == [("a", "Please note that it works.")]


def test_overlap_separates_near_duplicates_from_unsure(monkeypatch):
    s = spec("a", {"bad": "", "worse": "", "good": ""}, ["bad", "worse"])
    answers = [{"probabilities": {"bad": 0.4, "worse": 0.4, "good": 0.2}}] * 2 + [{"probabilities": {"bad": 0.5, "good": 0.5}}] * 2
    monkeypatch.setattr(rh, "answers_for", lambda rid, spec, cases: [({}, a) for a in answers])
    out = rh.overlap({"a": s}, {"a": [{}] * 4})
    assert out["problems"] == ["a: choices 'bad' and 'worse' split the probability on 2 of 4 cases"]
    assert ("a", "bad", "good", 2, 4, False) in out["rows"]  # opposite sides: reported, not a problem


def test_choice_overlap_and_catalog_are_clean_for_this_repo(monkeypatch):
    monkeypatch.setenv("JEV_REPLAY", str(HERE / "fixtures/jev"))
    specs, labels = rh.judge.load_specs(), rh.load_labels()
    assert rh.catalog(specs, labels)["problems"] == []
    assert rh.overlap(specs, labels)["problems"] == []
