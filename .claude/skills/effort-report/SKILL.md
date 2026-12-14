---
name: effort-report
description: Report how much effort one sensible-docs PR took Frances, as counts and sizes of the prompts she typed, the PR comments she wrote, her hand commits, and what changed after merge, then save her check of whether the numbers match how it felt. A docs PR is sized in words changed on its pages, with ReadMe edits after merge and the percent of its claims that tests cover; a tooling PR (skills, scripts, settings) is sized in lines changed, with the rework follow-up PRs did on its lines. The "Report the effort" step of pipeline-for-pr. Invoke when she asks for an effort report or effort stats on a docs or tooling PR, asks how much effort or back-and-forth a PR took, says she's finished her post-merge edits and wants the numbers, or asks for past effort records. Not for wrapping up a PR she just merged; close-docs-pr does that and then points here.
argument-hint: "<docs-pr-number> | list"
allowed-tools: Bash(python3 scripts/docs_pr_metrics/effort.py:*), Read
---

The script does the measuring; this skill runs it, shows the result, and records Frances's check. Each save commits and pushes the record to the private repo `fscelliott/sensible-docs-private`, through `DOCS_EFFORT_DIR` in `.claude/settings.json`; if the script says the push failed, tell her. Don't recount anything by hand or adjust the numbers: if a number looks wrong, say which one and why, and let the record stand. Design and limits: `.claude/sessions/effort-report/design.md`.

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
- It's a tooling PR, so its ratios are per line, and compare only with other tooling PRs. A follow-up PR that changed the lines may have extended the feature rather than fixed it.
- More than a fifth of the prompts are unsorted, or a large item looks misclassified.

## Step 3 — Guess both sizes

Guess two things, each as a t-shirt size, and name in one sentence what drove each guess. Save both before Step 4, so her answer can't be shaped by a guess saved after it; the script refuses her feature size until both are saved.

**The PR's effort.** The counts miss most of what a PR cost in judgment: decisions made in conversation, scope that changed midway, and days spent between sessions. Guess from what you know of the work, the report included.

| Size | Roughly |
|---|---|
| S | One sitting; a few prompts and no real decisions |
| M | One or two sessions; a handful of decisions or one round of corrections |
| L | Several sessions or days; scope changed once, or 5 to 10 decisions |
| XL | A week or more, a split or a rescope, or more than 10 decisions |

**The feature's difficulty.** How hard the feature itself was to document, apart from how the work with you went. Guess from the engine PR, its research, and the pages the PR touched.

| Size | Roughly |
|---|---|
| S | One parameter or behavior on one page, clear from the engine PR |
| M | A few parameters or one new concept; one or two pages; one open question for the engineer |
| L | A new method or a behavior that interacts with others; several pages; took digging to understand |
| XL | Changes how existing features work across the docs, or so underspecified that the behavior had to be found by testing |

Name any drivers that apply, from `complex`, `hard-to-understand`, `broad-impact` (touches many other docs or product areas), and `underspecified`.

```bash
python3 scripts/docs_pr_metrics/effort.py guess <N> <S|M|L|XL> "<what drove the effort guess, in one sentence>"
python3 scripts/docs_pr_metrics/effort.py guess-feature <N> <S|M|L|XL> "<what drove the difficulty guess, in one sentence>" [--drivers <driver>,<driver>]
```

Show both under the report.

## Step 4 — Ask for her sizes

Ask all three in one question, answerable in one line: what size was this PR's effort for her, how hard was the feature itself, and how satisfied was she with the whole experience, from 0 to 1, where 0.7 passes? Give your size guesses as the recommendation, and the drivers as options for the feature. Don't guess her satisfaction. Save her answer with any reason she gives, in her words:

```bash
python3 scripts/docs_pr_metrics/effort.py verdict <N> <effort size> <feature size> "<her reason, or empty>" [--drivers <driver>,<driver>] [--satisfaction <0-1>]
```

If she gives only the effort size, leave out the feature size. Leave out `--satisfaction` if she gives none. The one-size form also works on records from before the feature rating.

When her size differs from your guess, her reason is the useful data. If it names something the report doesn't count, such as time spent reading the draft or testing in the app, add it to "Not counted" in the design doc on the next branch that touches this tool. `effort.py list` shows all four sizes side by side, with her satisfaction and whether it passes, so a guess that runs high or low over several PRs shows up, and so does effort that runs high against the feature's difficulty.
