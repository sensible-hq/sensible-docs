---
name: grade-draft
description: Grade a sensible-docs PR's draft on five goal-centered questions, and save every grade to the private repo so the deltas show where Claude's and Gemini's judgment of a draft differs from Frances's. Two separate invocations. `claude` is Claude's own grade, blind right after drafting (iteration 0) and again after each revision from Gemini's review; it doesn't stop for Frances. `frances` comes last, after the review. Claude saves its guess of her grades, then she grades the final draft without seeing any other grade. The questions ask whether the draft's information architecture fits the reader's goal, whether its example shows a real situation, whether it conveys the feature's purpose simply within the product's feature set, whether a reader hits a step or concept gap, and whether it's right-sized. Each answer is a probability between 0 and 1. Used by pipeline-for-pr's grading steps and its Gemini review. Invoke when Frances asks to grade or rate a docs draft, or asks for past draft grades. Not for comparing two versions of a section line by line; use the doc comparison rubric in evals/rubric_doc_comparison.md for that.
argument-hint: "claude <docs-pr-number> [--iteration <k>] | frances <docs-pr-number> | list"
allowed-tools: Bash(python3 scripts/docs_pr_metrics/draft_grade.py:*), Bash(gh pr view:*), Bash(gh pr diff:*), Bash(git diff:*), Bash(git rev-parse:*), Read, Glob, Grep
---

Frances's grades are the control, and every other grade is the experiment, so she grades last and sees no other grade first. The script saves each grade to `draft-grades/records/pr-<N>.json` in the private repo `fscelliott/sensible-docs-private`, next to `DOCS_EFFORT_DIR`, and commits and pushes after each save. Every save adds to the record; no grade replaces an earlier one. If the script says the push failed, tell her. The record's format is in `design/grade-draft/design.md`.

Parse **$ARGUMENTS**:
- `claude <N> [--iteration <k>]`: follow "Claude grades" below. `k` is 0 unless given.
- `frances <N>`: read `frances.md` in this folder in full, and follow it.
- `list`: run `python3 scripts/docs_pr_metrics/draft_grade.py list`, show the table, and stop. It shows only drafts Frances has graded.

## Keep every grade hidden until Frances grades

Until she has saved her grades for the PR, no grade, why, or guess of yours, and no grade of Gemini's, goes in any reply, report, commit message, PR text, or committed file, and none shapes how you ask her. If she asks for them first, say they stay hidden until she grades. `draft_grade.py` prints none.

## Claude grades

Iteration 0 is your blind grade of the draft as you wrote it, before Gemini's review. Iteration `k` is your grade of the draft you revised and committed after Gemini's round `k`. This invocation doesn't stop for Frances.

### Step 1 — Read the draft

Find the docs PR's changed pages under `docs/` with `gh pr view <N> --json files,headRefName`, and read each page in full on the PR branch, with its diff against `v0`. Read the engine PR the docs PR cites, and the research the pipeline checklist recorded for it, so you know the feature's purpose and its readers. Grade the draft as it stands, not the work it took or the feedback it answered. Don't read your earlier iterations' grades or Gemini's from the record: each iteration is graded fresh.

### Step 2 — Grade it and save

The questions live in `evals/rubric_eval_1st_draft.md`; print them with `python3 scripts/docs_pr_metrics/draft_grade.py questions`. For each, write a calibrated probability that the answer is yes, and a one-sentence why that quotes the line or names the gap that decides it. The rubric's `Pass threshold` line is the grade at which a question passes. Calibrate as `evals/rubric_doc_comparison.md` says: around 0.50 means you can't tell, and don't go above 0.80 on a judgment you can't check.

Commit the docs first: the commit you pass is the one you graded. Save in one call, and don't repeat any number or why outside it:

```bash
python3 scripts/docs_pr_metrics/draft_grade.py claude <N> --iteration <k> --commit "$(git -C <worktree> rev-parse --short=12 HEAD)" <page>... <<'EOF'
{"grades": [{"p": 0.0, "why": "..."}, ...five...]}
EOF
```

The script refuses an iteration out of order, iteration 0 once Gemini has reviewed the PR, and any grade after Frances's. Report only that iteration `k` is saved, and its commit, then return to the step that called this one.
