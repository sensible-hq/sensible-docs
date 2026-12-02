---
name: effort-report
description: Report how much effort one docs PR took Frances, as counts and sizes of the prompts she typed, the PR comments she wrote, her hand commits, and her post-merge edits, plus the percent of the PR's claims that tests cover, then save her check of whether the numbers match how it felt. Step 9 of pipeline-for-pr. Invoke when she asks for an effort report or effort stats on a docs PR, asks how much effort or back-and-forth a PR took, says she's finished her post-merge edits and wants the numbers, or asks for past effort records. Not for wrapping up a PR she just merged; close-docs-pr does that and then points here.
argument-hint: "<docs-pr-number> | list"
allowed-tools: Bash(python3 scripts/docs_pr_metrics/effort.py:*), Read
---

The script does the measuring; this skill runs it, shows the result, and records Frances's check. Don't recount anything by hand or adjust the numbers: if a number looks wrong, say which one and why, and let the record stand. Design and limits: `.claude/sessions/effort-report/design.md`.

## Step 1 — Run it

- `list` as the argument: run `python3 scripts/docs_pr_metrics/effort.py list` from the repo root, show the table, and stop.
- A PR number: run `python3 scripts/docs_pr_metrics/effort.py report <N>` from the repo root, or from any worktree. It needs `TYPESAFE_API_KEY` for Jev; if it's missing, run `source ~/.bashrc` first. A rerun answers from recorded Jev responses where it can, and keeps an earlier check.
- No argument: ask for the PR number.

If the PR isn't merged, the script stops. Tell Frances and stop.

## Step 2 — Show the report

Show the script's report as it printed it. Then add at most three lines on anything that makes a number less trustworthy for this PR, only if it applies:

- The post-merge window is still open, so post-merge edits may grow. Say the date to rerun after.
- No session was found, so the prompt count is 0 because the transcripts are missing, not because there were no prompts. This happens for sessions run on another machine and for transcripts older than the retention period.
- Claim coverage is unknown because no claims list was saved for this PR.
- More than a fifth of the prompts are unsorted, or a large item looks misclassified.

## Step 3 — Ask for her check

Ask one question: does this match how the PR felt?

- a. about right
- b. it took more effort than this shows
- c. it took less effort than this shows

Save her answer with any reason she gives, in her words:

```bash
python3 scripts/docs_pr_metrics/effort.py verdict <N> <about-right|more|less> "<her reason, or empty>"
```

A "more" or "less" answer with a reason is the useful data: if her reason names something the report doesn't count, such as time spent reading the draft or testing in the app, add it to "Not counted" in the design doc on the next branch that touches this tool.
