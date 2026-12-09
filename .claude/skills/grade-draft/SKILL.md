---
name: grade-draft
description: Grade the first draft of a sensible-docs PR on five goal-centered questions, Claude first and blind, then Frances, and save both to the private repo so the deltas show where Claude's judgment of a draft differs from hers. The questions ask whether the draft's information architecture fits the reader's goal, whether its example shows a real situation, whether it conveys the feature's purpose simply within the product's feature set, whether a reader hits a step or concept gap, and whether it's right-sized. Each answer is a probability between 0 and 1. Runs after the "Draft the docs" step of pipeline-for-pr. Invoke when Frances asks to grade or rate a docs draft, or asks for past draft grades. Not for comparing two versions of a section line by line; use the doc comparison rubric in evals/rubric_doc_comparison.md for that.
argument-hint: "<docs-pr-number> | list"
allowed-tools: Bash(python3 scripts/docs_pr_metrics/draft_grade.py:*), Bash(gh pr view:*), Bash(gh pr diff:*), Bash(git diff:*), Read, Glob, Grep
---

Frances's grades are the control and yours are the experiment, so she must answer without seeing yours. The script saves each set to `draft-grades/records/pr-<N>.json` in the private repo `fscelliott/sensible-docs-private`, next to `DOCS_EFFORT_DIR`, and commits and pushes after each save. If the script says the push failed, tell her.

`list` as the argument: run `python3 scripts/docs_pr_metrics/draft_grade.py list`, show the table, and stop. It shows only drafts both of you have graded.

## Step 1 — Read the draft

Find the docs PR's changed pages under `docs/` with `gh pr view <N> --json files,headRefName`, and read each page in full on the PR branch, with its diff against `v0`. Read the engine PR the docs PR cites, and the research the pipeline checklist recorded for it, so you know the feature's purpose and its readers. Grade the draft as it stands, not the work it took.

## Step 2 — Grade it yourself, blind

The questions live in `evals/rubric_eval_1st_draft.md`; print them with `python3 scripts/docs_pr_metrics/draft_grade.py questions`. For each, write a calibrated probability that the answer is yes, and a one-sentence why that quotes the line or names the gap that decides it. The rubric's `Pass threshold` line is the grade at which a question passes. Calibrate as `evals/rubric_doc_comparison.md` says: around 0.50 means you can't tell, and don't go above 0.80 on a judgment you can't check. Then guess what Frances will answer to each question.

Save both in one call, and don't repeat any number or why outside it:

```bash
python3 scripts/docs_pr_metrics/draft_grade.py claude <N> <page>... <<'EOF'
{"grades": [{"p": 0.0, "why": "..."}, ...five...], "guess": [0.0, 0.0, 0.0, 0.0, 0.0]}
EOF
```

Until she has saved her grades, don't show, hint at, or summarize your grades or your guess in any reply, and don't let them shape how you ask. If she asks for them first, say they stay hidden until she grades.

## Step 3 — Ask for her grades

Give her the branch link to each changed page, then the five questions from Step 2 word for word, numbered. Ask her to answer on one line with five numbers between 0 and 1 in question order, optionally followed by a note, for example `0.8 0.4 0.7 0.6 0.9 the example felt made up`. Offer no recommendation and no default.

## Step 4 — Save her grades

```bash
python3 scripts/docs_pr_metrics/draft_grade.py frances <N> <p1> <p2> <p3> <p4> <p5> <her note, in her words>
```

If she answers in another form, confirm your reading of it in one line before saving. After the save, show the five rows for this PR from `list`: her grade, yours, your guess, and the two deltas. Her note is the useful data where a delta is large; don't argue with it.
