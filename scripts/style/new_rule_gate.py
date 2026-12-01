#!/usr/bin/env python3
"""Gate for new style rules: a rule added since the base branch must be registered, tested, and settled
against every other rule and every skill.

  python3 scripts/style/new_rule_gate.py [--base origin/v0] [--html PATH] [--summary]

A rule is new when its registry id isn't in the base branch's registry, or when it gained a Vale rule
or a judgment spec the base branch doesn't have. Each new rule must have:

  every rule      a clean registry entry (check_registry.py), and no open pair with another rule in
                  check_overlap.py: fixtures, wording, and Jev, for the pairs that include the new rule
  Vale            a fixture with at least one fail line and one pass line
  judgment        a label file with at least 6 cases and 3 violations, and a stored calibration
                  (calibrate.py --write)
  prose           at least one stated_in place with its marker
  and             no skill, template, or preference that restates it without its marker, or contradicts it
                  (skill_rules.py, one Jev request per section)

The Jev layers need TYPESAFE_API_KEY. Answers for rule pairs are cached in .cache/rule-overlap.json.
Exits 1 if a new rule fails, 0 otherwise (including when there are no new rules).
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_overlap  # noqa: E402
import check_registry  # noqa: E402
import jev  # noqa: E402
import judge  # noqa: E402

ROOT = judge.ROOT
LABELS = ROOT / "style-rules/judgment/labels"


def git(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def load_registry() -> list[dict]:
    return yaml.safe_load(check_registry.REGISTRY.read_text()) or []


def base_state(base: str) -> dict:
    """The base branch's registry ids, Sensible Vale rules, and judgment specs."""
    reg = git("show", f"{base}:style-rules/registry.yaml")
    if reg.returncode:
        raise SystemExit(f"new_rule_gate: can't read the registry at {base}: {reg.stderr.strip()}")
    files = git("ls-tree", "-r", "--name-only", base, "--", ".github/styles/Sensible", "style-rules/judgment").stdout.split()
    return {"ids": {r["id"] for r in yaml.safe_load(reg.stdout) or []},
            "vale": {f"Sensible.{Path(f).stem}" for f in files if f.startswith(".github/styles/Sensible/")},
            "specs": {f for f in files if f.startswith("style-rules/judgment/") and f.count("/") == 2}}


def new_rules(registry: list[dict], base: dict) -> list[dict]:
    out = []
    for r in registry:
        enf = r.get("enforced_by") or {}
        if (r["id"] not in base["ids"] or any(v.startswith("Sensible.") and v not in base["vale"] for v in enf.get("vale") or [])
                or any(s not in base["specs"] for s in enf.get("judgment") or [])):
            out.append(r)
    return out


def fixture_lines(path: Path) -> tuple[int, int]:
    from test_rules import MARK
    kinds = [m.group(1) or m.group(2) for m in (MARK.search(l) for l in path.read_text().splitlines()) if m]
    return kinds.count("fail"), kinds.count("pass")


def check_rule(r: dict, specs: dict, registry_problems: list[str]) -> list[str]:
    """What blocks one new rule, apart from its pairs with other rules and with skills."""
    rid, kind = r["id"], r.get("kind")
    enf = r.get("enforced_by") or {}
    problems = [p for p in registry_problems if p.startswith(f"{rid}:")]

    if enf.get("vale"):
        fx = r.get("fixture")
        if not fx or not (ROOT / fx).is_file():
            problems.append(f"{rid}: a Vale rule needs a fixture in style-rules/tests/")
        else:
            fails, passes = fixture_lines(ROOT / fx)
            if not fails or not passes:
                problems.append(f"{rid}: fixture {fx} needs at least one fail line and one pass line ({fails} fail, {passes} pass)")

    if kind == "judgment":
        spec = specs.get(rid)
        path = LABELS / f"{rid}.yaml"
        cases = (yaml.safe_load(path.read_text()) or {}).get("cases") or [] if path.is_file() else []
        if spec and ((spec.get("check") or {}).get("find") or {}).get("kind") != "manual":
            bad = set((spec["check"].get("verdicts") or {}).get("violation") or [])
            n_bad = sum(c.get("expected") in bad for c in cases)
            if len(cases) < judge.MIN_CASES or n_bad < judge.MIN_VIOLATIONS:
                problems.append(f"{rid}: needs a label file with at least {judge.MIN_CASES} cases and {judge.MIN_VIOLATIONS} "
                                f"violations (style-rules/judgment/labels/{rid}.yaml has {len(cases)} cases, {n_bad} violations)")
            if not spec.get("calibration"):
                problems.append(f"{rid}: no stored calibration; run python3 scripts/style/calibrate.py --rules {rid} --write")

    if kind == "prose" and not r.get("stated_in"):
        problems.append(f"{rid}: a prose rule needs at least one stated_in place with its marker")
    return problems


def pair_problems(ids: set) -> dict:
    """Open pairs between a new rule and any other rule, from all three layers of check_overlap.py."""
    by_id = {r["id"]: r for r in check_overlap.load_rules()}
    settled, stale = check_overlap.load_settled(by_id)
    found = check_overlap.fixture_findings(by_id) + check_overlap.wording_findings(by_id)
    out = {rid: [] for rid in ids}
    try:
        found += check_overlap.jev_findings(by_id, cache_path=check_overlap.CACHE, involving=ids)
    except jev.JevUnavailable as e:
        for rid in ids:
            out[rid].append(f"{rid}: couldn't ask Jev about its pairs with other rules ({e}); run with TYPESAFE_API_KEY, "
                            "or let CI run it with the repo's key")
    found = [f for f in found if f[0] in ids or f[1] in ids]
    open_, backlog, _ = check_overlap.classify(found, settled, check_overlap.overrides(by_id))
    for a, b, kind, evidence in open_:
        for rid in {a, b} & ids:
            other = b if rid == a else a
            out[rid].append(f"{rid}: {kind} with {other} ({evidence}); settle it in style-rules/overlaps.yaml "
                            f"(hash {check_overlap.pair_hash(by_id[a], by_id[b])}) or add overrides to the winning rule")
    return out


def skill_problems(registry: list[dict], ids: set) -> dict:
    """Skills, templates, and preferences that restate a new rule without its marker, or contradict it.
    One Jev request per section, with a question for each new rule."""
    import skill_rules
    try:
        res = skill_rules.scan(skill_rules.files(), registry, ids)
    except jev.JevUnavailable as e:
        return {rid: [f"{rid}: couldn't check the skills ({e}); run with TYPESAFE_API_KEY, "
                      "or let CI run it with the repo's key"] for rid in ids}
    out = {rid: [] for rid in ids}
    for f in res["findings"]:
        if not f["ok"]:
            out[f["rule"]].append(f"{f['rule']}: {f['file']}:{f['line']} ({f['heading']}) {f['kind']} it (p {f['p']:.2f}); "
                                  "point to the guide, add the rule's marker and a stated_in entry, or record an exception")
    return out


def run(base: str) -> dict:
    """{rule id: problems} for each new rule."""
    registry = load_registry()
    new = new_rules(registry, base_state(base))
    if not new:
        return {}
    ids = {r["id"] for r in new}
    specs, reg_problems = judge.load_specs(), check_registry.check(registry)
    out = {r["id"]: check_rule(r, specs, reg_problems) for r in new}
    for extra in (pair_problems(ids), skill_problems(registry, ids)):
        for rid, problems in extra.items():
            out[rid] += problems
    return out


def report_html(results: dict, base: str) -> str:
    import report_html as h
    failed = sum(1 for p in results.values() if p)
    rows = [[f"<code>{h.e(rid)}</code>", h.chip("fail" if p else "pass", "Blocked" if p else "Passes"),
             "<br>".join(h.e(x) for x in p) or "All checks pass"] for rid, p in results.items()]
    body = h.table(["Rule", "Result", "Problems"], rows) if rows else "<p>No new rules since the base branch.</p>"
    return h.page("New style rule gate", f"Rules added since {base}: registered, tested, and settled against every other rule and skill",
                  [h.card(f"New rules ({len(results)})", body)],
                  ("fail", f"{failed} blocked") if failed else ("pass", "No new rule blocked"))


def summary_md(results: dict, base: str, report_url: str | None) -> str:
    lines = [f"## New style rule gate: {'❌ ' + str(sum(1 for p in results.values() if p)) + ' blocked' if any(results.values()) else '✅ passed'}", ""]
    if report_url:
        lines += [f"**[Open the full HTML report]({report_url})** (opens in the browser; you need to be signed in to GitHub)", ""]
    if not results:
        return "\n".join(lines + [f"No new rules since `{base}`."])
    lines += ["| Rule | Result | Problems |", "| --- | --- | --- |"]
    for rid, p in results.items():
        cell = "<br>".join(x.replace("|", "\\|") for x in p)
        lines.append(f"| `{rid}` | {'❌ Blocked' if p else '✅ Passes'} | {cell} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="origin/v0")
    ap.add_argument("--html")
    ap.add_argument("--summary", action="store_true", help="print the run summary (Markdown) of the last run, instead of the plain report")
    ap.add_argument("--report-url")
    a = ap.parse_args(argv)
    state = Path(tempfile.gettempdir()) / "new-rule-gate.json"
    if a.summary and state.is_file():  # the run summary after the upload step: don't judge again
        results = json.loads(state.read_text())
    else:
        results = run(a.base)
        state.write_text(json.dumps(results))
    if a.html:
        import report_html as h
        h.write(Path(a.html), report_html(results, a.base))
    if a.summary:
        print(summary_md(results, a.base, a.report_url))
    else:
        for rid, problems in results.items():
            print(f"{rid}: {'blocked' if problems else 'passes'}")
            for p in problems:
                print(f"    {p}")
        print(f"{len(results)} new rules since {a.base}, {sum(1 for p in results.values() if p)} blocked")
    return 1 if any(results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
