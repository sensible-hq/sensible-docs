---
name: update-pipeline
description: Change the pipeline-for-pr skill and its step evidence checks. Audits recent pipeline runs for adapted and skipped steps and failed evidence lines, sorts each into a gap in the pipeline or an error in the checker, then changes the skill, its checklist template, evidence.yaml, the checker and its tests, and the Stop hook together, proves the change on real transcripts, and opens a tooling PR. Invoke when Frances asks to fix, change, or improve pipeline-for-pr, its evidence checks, or its Stop hook, or to learn from how a pipeline run went. Not for running the pipeline on an engine PR; pipeline-for-pr does that.
argument-hint: "[what to change, or a pipeline run's checklist or session to learn from]"
disable-model-invocation: true
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`, `$APP_REPO`. See `.claude/repos.md`.

You are changing `pipeline-for-pr`, the skill that takes an engine PR to a tested docs PR, and the checks that prove each of its steps ran. The input is **$ARGUMENTS**: what Frances wants changed, or a run to learn from. Work on a branch in a sibling worktree, as `CLAUDE.md` describes.

## Step 1 — Read the intent

Read these in full before you change anything, rather than relying on a summary of them:
- `.claude/skills/pipeline-for-pr/SKILL.md`, `checklist-template.md`, `evidence.yaml`, and `style-pass.md`, the style pass step's procedure, in the same folder.
- `design/pipeline-step-evidence/design.md` and `implementation.md`, for why the evidence is checked by a script and a `Stop` hook, how a step's window opens and closes, and the known limits.
- `scripts/pipeline/step_evidence.py`, its tests in `scripts/pipeline/test/`, and `.claude/hooks/pipeline_evidence_gate.py`.

Keep the pipeline's design: it runs other skills and adds no writing rules of its own, and the agent running it never judges its own evidence. If a change needs a different design, say so to Frances before you make it.

## Step 2 — Audit recent runs

Find the pipeline checklists, in the main checkout and in every worktree: files matching `.claude/sessions/*/checklist.md` whose first line is `# Checklist: pipeline for sensible#<number>`. Take the runs from the last few weeks, or the run named in the arguments.

From each, collect every `Adapted:` and `Skipped:` line, every decision recorded in place of Frances's reply in an unattended run, and every ❌ and ⚠️ line. For the evidence lines, read the evidence blocks in the run's transcripts, `~/.claude/projects/*/<session-id>.jsonl` for each ID on the checklist's `Claude Code session ID:` line, and run the checker on each step:

```
python3 scripts/pipeline/step_evidence.py --checklist <checklist> --step <N>
```

Read the checklist and transcripts only. A checklist outside a repo is checked against the repo the script is in, so copy one to a scratch directory to check it without touching its worktree.

Sort each finding into one of two kinds, and say which, with its transcript line or checklist line:
- **A pipeline gap**: the step's instructions didn't fit what the run needed, so the agent adapted, skipped, or decided something the skill doesn't cover. Fix it in the skill or the template.
- **A checker error**: the step was done, but the checker missed it, or the step wasn't done and the checker passed it. Fix it in `evidence.yaml` or `step_evidence.py`.

A step or resource an experiment run lists under `Skipped on purpose:` is a control Frances chose, not a finding; its ⏭️ lines are expected.

Show Frances the sorted list, and agree with her which to fix, before you edit.

## Step 3 — Change the files together

A change to what a step does usually changes what proves it. Keep each step's **Reads:** and **Writes:** lines, its checklist fields, and its `file`, `read`, and `cites` checks in step with each other. Change these together, in one PR:
- `.claude/skills/pipeline-for-pr/SKILL.md`
- `.claude/skills/pipeline-for-pr/checklist-template.md`
- `.claude/skills/pipeline-for-pr/style-pass.md`, if the style pass step changes. Only that step reads it, because its read opens the step's window.
- `.claude/skills/pipeline-for-pr/evidence.yaml`
- `scripts/pipeline/step_evidence.py`, with a test in `scripts/pipeline/test/test_step_evidence.py` for each behavior you add or fix. Each test should fail against the old code.
- `.claude/hooks/pipeline_evidence_gate.py`, if what the hook asks for changes.
- `design/pipeline-step-evidence/design.md` and `implementation.md`, if a check kind, the windows, or the hook changes.
- `.claude/skills/experiment-run/SKILL.md`, if a step's skips, its resources, or the scripts' `--run` handling changes.

Match the voice of the existing skill text. Name findings and steps in words, not shorthand codes, in every file, commit, and PR text.

## Step 4 — Check the cross-skill references

The pipeline names another skill's step by its heading, as the "Identify affected docs" step of `update-docs-from-pr`, never by its number, because other skills get renumbered. Check that every heading the pipeline names exists in the named skill's `SKILL.md`. `test_cross_skill_references_name_existing_headings` checks the references written in that form; read the skill for any written another way.

If a named skill has an open PR that renames or adds steps, check its headings on that PR's branch too, and word the reference so it holds either way.

## Step 5 — Prove it

1. Run the tests: `cd scripts/pipeline/test && python3 -m pytest -q`.
2. Run the checker on a real transcript that should pass and one that should fail, for each step you changed, and say what each shows. A run from the audit is the usual source of the failing one.
3. Run `python3 scripts/style/check_registry.py`, and, if the change touched a skill's description, `python3 scripts/style/skill_overlap.py`, which needs `TYPESAFE_API_KEY`.

## Step 6 — Open the PR

Commit, push, and open or update a tooling PR as the bot, `"$DOCS_DIR/scripts/bot/gh-bot"`, as `CLAUDE.md` describes. The body says why, what changed in each file, and the results from Step 5, including the checker's output on both transcripts.
