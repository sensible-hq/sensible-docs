#!/usr/bin/env python3
"""Claude Code Stop hook: a pipeline-for-pr or changelog handoff has to carry the script-checked evidence for its step.

Does nothing unless this session has a pipeline or changelog checklist: a .claude/sessions/*/checklist.md, in the
main checkout or any worktree, headed "# Checklist: pipeline for sensible#..." or "# Checklist: changelog
<month>-<year>", whose "Claude Code session ID:" line
lists this session.

Runs scripts/pipeline/step_evidence.py for each step the reply has to report, and looks for each step's evidence
block, verbatim, in an assistant message from this session:
- the current step (the first that's neither ticked nor skipped), once it has started. A step that hasn't started
  has no block, so it needs nothing.
- every ticked step after the highest step whose block has been shown. In an unattended run several steps finish
  in one turn, and the reply has to carry each one's block, not only the current step's.
If a block is missing, blocks the stop and hands the blocks to the agent to paste. Once a block has been shown,
later stops pass until the evidence changes.

Also blocks every stop while the current step, once it has started, has a failing `gate` check: a gated earlier step,
such as the Gemini review, the style pass, or Frances's grades, whose evidence isn't all ✅. Showing the block doesn't
clear that; finishing the gated step does. Lets the stop through when stop_hook_active is set, so a turn can't loop.

Design: design/pipeline-step-evidence/design.md.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/pipeline"))
import step_evidence as se  # noqa: E402


def find_checklist(cwd: Path, session_id: str) -> Path | None:
    out = subprocess.run(["git", "-C", str(cwd), "worktree", "list", "--porcelain"], capture_output=True, text=True)
    roots = [Path(l.removeprefix("worktree ")) for l in out.stdout.splitlines() if l.startswith("worktree ")]
    for root in roots or [cwd]:
        for path in sorted((root / ".claude/sessions").glob("*/checklist.md")):
            try:
                text = path.read_text()
            except OSError:
                continue
            if se.workflow_for(text) and session_id in (se.header_value(text, "Claude Code session ID") or ""):
                return path
    return None


SHOWN_RE = re.compile(r"evidence-id: step (\d+) · [0-9a-f]{10}")


def normalize(text: str) -> str:
    return " ".join(text.split())


def steps_to_report(base: dict, shown: list[str]) -> list:
    """The steps whose blocks the reply needs: ticked steps after the highest step with a block shown, then the
    current step if it has started."""
    highest = max((int(n) for text in shown for n in SHOWN_RE.findall(text)), default=0)
    steps = base["checklist"]["steps"]
    due = [s for s in steps if s.ticked and s.number > highest and s.number in base["spec"]]
    current = se.current_step(base["checklist"])
    return due + ([current] if current else [])


def gate_failures(base: dict) -> list[str]:
    """A line for each failing `gate` check of a step that has begun: the current step once it has started, or a
    later step whose skill has been read or whose checklist fields have been filled, which is starting it without
    ticking the gated step."""
    current = se.current_step(base["checklist"])
    if current is None:
        return []
    lines = []
    for step in base["checklist"]["steps"]:
        checks = base["spec"].get(step.number, [])
        if step.number < current.number or not any(c["kind"] == "gate" for c in checks):
            continue
        outcome = se.outcome_for(base, step)
        if step.number == current.number:
            began = outcome["started"]
        else:
            window = se.step_windows(base["spec"], base["events"], base["roots"], step.number).get(step.number)
            prefilled = se.template_fields(base["checklist"]["template"]).get(step.number, set())
            began = step.ticked or bool(window and window.hit) or any(
                filled and name not in prefilled for name, filled, _, _ in step.fields)
        if began:
            lines += [f"- Step {step.number} is blocked: {r.label}: {r.detail}"
                      for c, r in zip(checks, outcome["results"]) if c["kind"] == "gate" and r.status not in se.PASSING]
    return lines


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    session_id, transcript = event.get("session_id"), event.get("transcript_path")
    if not session_id or not transcript or event.get("stop_hook_active"):
        return 0
    checklist = find_checklist(Path(event.get("cwd") or "."), session_id)
    if checklist is None:
        return 0
    try:
        base = se.prepare(checklist, Path(transcript))
    except (OSError, ValueError) as e:
        print(f"pipeline evidence check failed: {e}", file=sys.stderr)
        return 0
    shown = [e.value for e in base["events"] if e.kind == "text"] + [event.get("last_assistant_message") or ""]
    shown_normalized = [normalize(text) for text in shown]
    gates = gate_failures(base)
    missing = []
    for step in steps_to_report(base, shown):
        outcome = se.outcome_for(base, step)
        if not outcome["started"]:
            continue
        block = se.render(outcome)
        if not any(normalize(block) in text for text in shown_normalized):
            missing.append((step.number, block))
    if not missing and not gates:
        return 0
    parts = []
    if gates:
        parts.append(f"This {base['checklist']['workflow']} run has gone past a step whose evidence fails, and the next step can't "
                     "proceed until it passes. Go back and finish it, and don't report the later step as done. If "
                     "only Frances can unblock it, such as her grades of the final draft, ask her and say the run "
                     "is stopped.\n\n" + "\n".join(gates))
    if missing:
        numbers = ("step " if len(missing) == 1 else "steps ") + ", ".join(str(n) for n, _ in missing)
        parts.append(f"This is a {base['checklist']['workflow']} session, and the reply doesn't carry the evidence for {numbers}. "
                     "End the report with each block below, verbatim and unedited, so Frances can check the step. If "
                     "a line is ❌ or ⚠️, say why after the block in your own words; don't change the block.\n\n"
                     + "\n\n".join(block for _, block in missing))
    reason = "\n\n".join(parts)
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
