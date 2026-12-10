---
name: grade-draft
description: Grade a sensible-docs PR's draft on five questions teleology-centric aboutthe draft, and save every grade to the private repo so the deltas show where other graders' judgment of a draft differs from Frances's. Two separate invocations. `claude` is Claude's own grade, blind right after drafting (iteration 0) and again after each revision; it doesn't stop for Frances. `frances` comes last. Claude saves its guess of her grades, then she grades the final draft without seeing any other grade. Each answer is a probability between 0 and 1. Invoke when Frances asks to grade or rate a docs draft, or asks for past draft grades. Not for comparing two versions of a section line by line; use the doc comparison rubric in evals/rubric_doc_comparison.md for that.
argument-hint: "claude <docs-pr-number> [--iteration <k>] | frances <docs-pr-number> | list | compare <docs-pr-number>"
allowed-tools: Bash(python3 scripts/docs_pr_metrics/draft_grade.py:*), Bash(gh pr view:*), Bash(gh pr diff:*), Bash(git diff:*), Bash(git rev-parse:*), Read, Glob, Grep
---

Frances's grades are the control, and every other grade is the experiment, so she grades last and sees no other grade first. The script saves each grade to `draft-grades/records/pr-<N>.json` in the private repo `fscelliott/sensible-docs-private`, next to `DOCS_EFFORT_DIR`, and commits and pushes after each save. Every save adds to the record; no grade replaces an earlier one. If the script says the push failed, tell her. The record's format is in `design/grade-draft/design.md`.

In an experiment run, which `experiment-run` sets up, pass `--run <label>` to every save, after the subcommand and the PR number, and read the pages on the run's branch rather than the docs PR's. The run's grades go to its own record, and every refusal below applies within the run.

Parse **$ARGUMENTS**:
- `claude <N> [--iteration <k>]`: follow "Claude grades" below. `k` is 0 unless given.
- `frances <N>`: read `frances.md` in this folder in full, and follow it.
- `list`: run `python3 scripts/docs_pr_metrics/draft_grade.py list`, show the table, and stop. It shows only drafts Frances has graded, with a column for the run, and `--run <label>` keeps one run.
- `compare <N>`: run `python3 scripts/docs_pr_metrics/draft_grade.py compare <N> --run <label>`, or with two `--run` labels, show the table, and stop. It hides every grade of a run Frances hasn't graded.

## Keep every grade hidden until Frances grades

Until she has saved her grades for the PR, no grade, why, or guess of yours, and no other grader's grade, goes in any reply, report, commit message, PR text, or committed file, and none shapes how you ask her. If she asks for them first, say they stay hidden until she grades. `draft_grade.py` prints none.

## Claude grades

Iteration 0 is your blind grade of the draft as you wrote it, before any review. Iteration `k` is your grade of the draft after its `k`th revision, graded on the commit that holds it. In `pipeline-for-pr`, your last iteration grades the commit its style pass made after the Gemini review, the commit Frances grades. This invocation doesn't stop for Frances.

### Step 1 — Read the draft

Find the docs PR's changed pages under `docs/` with `gh pr view <N> --json files,headRefName`, and read each page in full on the PR branch, with its diff against `v0`. Read the engine PR the docs PR cites, and its brief in `.claude/briefs/` if one exists, so you know the feature's purpose and its readers. Grade the draft as it stands, not the work it took or the feedback it answered. Don't read your earlier iterations' grades or any other grader's from the record: each iteration is graded fresh.

### Step 2 — Grade it and save

The questions live in `evals/rubric_eval_1st_draft.md`; print them with `python3 scripts/docs_pr_metrics/draft_grade.py questions`. For each, write a calibrated probability that the answer is yes, and a one-sentence why that quotes the line or names the gap that decides it. The rubric's `Pass threshold` line is the grade at which a question passes. Calibrate as `evals/rubric_doc_comparison.md` says: around 0.50 means you can't tell, and don't go above 0.80 on a judgment you can't check.

Commit the docs first: the commit you pass is the one you graded. Save in one call, and don't repeat any number or why outside it:

```bash
python3 scripts/docs_pr_metrics/draft_grade.py claude <N> --iteration <k> --commit "$(git -C <worktree> rev-parse --short=12 HEAD)" <page>... <<'EOF'
{"grades": [{"p": 0.0, "why": "..."}, ...five...]}
EOF
```

The script refuses an iteration out of order, iteration 0 once another grader has reviewed the PR, and any grade after Frances's. Report only that iteration `k` is saved, and its commit, then return to whatever invoked this skill.
