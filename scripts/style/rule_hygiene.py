#!/usr/bin/env python3
"""Check the Jev judgment specs' choices: one name, one meaning, and no two choices that split the same cases.
Pairs of rules are check_overlap.py's job.

  python3 scripts/style/rule_hygiene.py catalog
  python3 scripts/style/rule_hygiene.py overlap
  python3 scripts/style/rule_hygiene.py all [--html PATH]

catalog    Every choice name across the judgment specs. A problem: one name defined differently in two
           specs. A warning: a labeled case copied from its spec's criteria or examples, which tests the
           wording it was copied from rather than the rule.
overlap    From the recorded calibration answers (JEV_REPLAY), how often two choices of one spec both get
           probability >= 0.25 on the same case. Two choices on the same side of the verdict (both break
           the rule, or neither does) that split a third of the cases or more are near-duplicates. A split
           between a violating and a passing choice is Jev being unsure, and is reported, not a problem.

Exits 1 if any command finds a problem, 3 if Jev is unavailable.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jev  # noqa: E402
import judge  # noqa: E402

ROOT = judge.ROOT
SPECS = judge.SPECS
LABELS = SPECS / "labels"
REGISTRY = ROOT / "style-rules/registry.yaml"
SPLIT = 0.25          # a choice with at least this probability is "in play"
SPLIT_SHARE = 1 / 3   # a pair in play together on this share of cases is a near-duplicate


def norm(s: str) -> str:
    return re.sub(r"\W+", " ", str(s)).strip().lower()


def load_registry() -> list[dict]:
    return yaml.safe_load(REGISTRY.read_text()) or []


def load_labels() -> dict:
    return {p.stem: (yaml.safe_load(p.read_text()) or {}).get("cases") or [] for p in sorted(LABELS.glob("*.yaml"))}


# ------------------------------------------------------------------ catalog

def catalog(specs: dict, labels: dict) -> dict:
    """{choices: {name: [(spec, criterion)]}, problems: [...], copied: [(spec, text)]}"""
    choices = collections.defaultdict(list)
    for rid, spec in specs.items():
        for name, crit in ((spec.get("check") or {}).get("question") or {}).get("criteria", {}).items():
            choices[name].append((rid, str(crit)))
    problems = []
    for name, uses in sorted(choices.items()):
        meanings = {norm(c) for _, c in uses}
        if len(meanings) > 1:
            detail = "; ".join(f"{rid}: {c[:80]}" for rid, c in uses if norm(c) != norm(uses[0][1]) or rid == uses[0][0])
            problems.append(f"choice {name!r} means different things in {len(uses)} specs: {detail}")
    copied = []
    for rid, cases in labels.items():
        spec = specs.get(rid) or {}
        source = norm(json.dumps([((spec.get("check") or {}).get("question") or {}).get("criteria"), spec.get("examples")]))
        for c in cases:
            if len(norm(c["text"])) > 12 and norm(c["text"]) in source:
                copied.append((rid, c["text"]))
    return {"choices": dict(choices), "problems": problems, "copied": copied}


# ------------------------------------------------------------------ overlap

def answers_for(rid: str, spec: dict, cases: list[dict]) -> list[tuple[dict, dict]]:
    """(case, answer) for each labeled case, from Jev (or JEV_REPLAY): the same requests calibrate.py sends."""
    q = {judge.key(rid): jev.choice_question(spec["check"]["question"]["ask"], spec["check"]["question"]["criteria"])}
    out = []
    for case in cases:
        cand = {"text": case["text"], "context": case.get("context", case["text"]), "mark": case.get("mark")}
        state = judge.state_for({"title": "calibration case"}, "calibration", cand)
        out.append((case, (jev.call(state, q).get("answers") or {}).get(judge.key(rid)) or {}))
    return out


def overlap(specs: dict, labels: dict) -> dict:
    """{rows: [(spec, a, b, together, cases, same_side)], problems: [...]}"""
    rows, problems = [], []
    for rid, cases in labels.items():
        spec = specs.get(rid)
        if not spec or not cases:
            continue
        together = collections.Counter()
        for _, ans in answers_for(rid, spec, cases):
            live = sorted(c for c, p in (ans.get("probabilities") or {}).items() if p >= SPLIT)
            for i, a in enumerate(live):
                for b in live[i + 1:]:
                    together[(a, b)] += 1
        bad = set((spec["check"].get("verdicts") or {}).get("violation") or [])
        for (a, b), n in sorted(together.items()):
            same_side = (a in bad) == (b in bad)
            rows.append((rid, a, b, n, len(cases), same_side))
            if same_side and n / len(cases) >= SPLIT_SHARE:
                problems.append(f"{rid}: choices {a!r} and {b!r} split the probability on {n} of {len(cases)} cases")
    return {"rows": rows, "problems": problems}



def html_sections(cat=None, ovl=None) -> list[str]:
    import report_html as h
    out = []
    if cat is not None:
        rows = [[f"<code>{h.e(n)}</code>", "<br>".join(f"<b>{h.e(r)}</b>: {h.e(c)}" for r, c in uses)]
                for n, uses in sorted(cat["choices"].items()) if len(uses) > 1 or n != "other"]
        body = (h.table(["Problem"], [[h.e(p)] for p in cat["problems"]]) if cat["problems"] else "<p>No choice name means two things.</p>")
        body += "<h3>Labeled cases copied from their spec</h3>" + (
            h.table(["Rule", "Case"], [[f"<code>{h.e(r)}</code>", h.e(t)] for r, t in cat["copied"]]) if cat["copied"] else "<p>None.</p>")
        body += "<h3>Every choice</h3>" + h.table(["Choice", "Criteria by spec"], rows)
        out.append(h.card("Choice catalog", body, "One name, one meaning. A copied case tests the wording it was copied from.",
                          open_=bool(cat["problems"] or cat["copied"])))
    if ovl is not None:
        body = h.table(["Rule", "Choices", "Kind", "Cases split", "Share"], [
            [f"<code>{h.e(r)}</code>", f"{h.e(a)} / {h.e(b)}", "same side: near-duplicate?" if same else "opposite sides: Jev unsure",
             f"{n} of {t}", h.chip("fail" if same and n / t >= SPLIT_SHARE else ("warn" if n / t >= SPLIT_SHARE else "pass"), f"{n / t:.0%}")]
            for r, a, b, n, t, same in ovl["rows"]]) if ovl["rows"] else "<p>No two choices split a case.</p>"
        out.append(h.card("Choice overlap", body, f"Cases where two choices of one spec both get probability {SPLIT} or more.", open_=bool(ovl["problems"])))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["catalog", "overlap", "all"])
    ap.add_argument("--html")
    a = ap.parse_args(argv)
    specs, labels = judge.load_specs(), load_labels()
    results, problems = {}, []
    try:
        if a.command in ("catalog", "all"):
            results["cat"] = catalog(specs, labels)
            for rid, t in results["cat"]["copied"]:
                print(f"warning: {rid}: labeled case copied from the spec: {t[:90]!r}")
        if a.command in ("overlap", "all"):
            results["ovl"] = overlap(specs, labels)
    except jev.JevUnavailable as e:
        print(f"rule_hygiene: Jev unavailable: {e}", file=sys.stderr)
        return 3
    for r in results.values():
        problems += r["problems"]
    for p in problems:
        print(p)
    if a.html:
        import report_html
        report_html.write(Path(a.html), report_html.page("Style rule hygiene", "How the rules agree with each other",
                                                          html_sections(**results),
                                                          ("fail", f"{len(problems)} problems") if problems else ("pass", "No problems")))
    print(f"{len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
