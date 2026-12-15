---
name: experiment-run
description: Set up and run an experiment run of pipeline-for-pr, which re-runs pipeline skills on an engine or docs PR that already has a main run, under a label, and keeps every result apart from the main run's in the private repo. Confirms the label, records what the experiment changes and skips on purpose, creates its own branch and worktree off the main run's starting point with a marker that sends every save there to the run's own records, starts its checklist, and compares its grades with the main run's or another run's. Invoke when Frances says she's running an experiment, a control, or a re-run on a PR the pipeline already ran, such as "rerun 3609 without the style pass as an experiment". Not for a PR's first run; pipeline-for-pr does that.
argument-hint: "<engine-or-docs-pr-number> [what the experiment changes]"
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`. See `.claude/repos.md`.

An experiment run re-runs pipeline skills on a PR whose main run already exists, to see what a change does to the result. Its grades go to `draft-grades/records/runs/<label>/pr-<N>.json` in the private repo, beside the main run's `records/pr-<N>.json`, which nothing in the run touches; an effort report, if one runs, goes to `docs-effort/records/runs/<label>/pr-<N>.json` the same way. Every refusal in `draft_grade.py` and `review.py`, such as no Claude grade after Frances's, applies within the run, so a run never collides with the main run or another run.

The run travels with its worktree. The marker, `.claude/experiment-run.json`, committed on the experiment's own branch, tells `draft_grade.py`, `review.py`, and `effort.py` to save to the run's records when they run there; everywhere else they save to the main run. No skill passes a run label. The rules are in `scripts/docs_pr_metrics/runs.py`.

Once Frances says she's running an experiment, everything in the conversation runs in experiment mode until she says the experiment is over.

## Step 1 — Find the main run

Parse **$ARGUMENTS**: a PR number, then what the experiment changes. If the number is an engine PR, find its docs PR:

```
gh pr list --repo "$DOCS_REPO" --state all --search "sensible#<engine-pr>" --json number,title,state,headRefName,mergeCommit
```

If it's a docs PR, read the engine PR from its body. The experiment's records are kept under the main run's docs PR number, so if the main run has no docs PR yet, stop and tell Frances. Find the main run's checklist, a `.claude/sessions/*/checklist.md` headed `# Checklist: pipeline for sensible#<engine-pr>` with no experiment label, on the docs branch or in its worktree, and read it.

## Step 2 — Confirm the label and the changes

Propose a label from what she said, a slug of lowercase letters, digits, and single hyphens, such as `no-style-pass`. Check the run is new for this PR: `$DOCS_EFFORT_DIR/../draft-grades/records/runs/<label>/pr-<docs-pr>.json` doesn't exist. Then confirm in one line, and let her rename it or change the list:

> Experiment `no-style-pass` on sensible#3609 (docs #885): skips the full style pass in "Do the style pass". "Hand off for merge" and "Report the effort" are skipped, as in every experiment. OK?

Record what the experiment changes in two parts:
- **The note**: what the experiment tests, in her words, such as "does the full style pass help the first draft?". A change that isn't a skip, such as a different brief, goes here.
- **The skips on purpose**: each step or resource the run leaves out as a control, with the reason. Name a step as `step <N>`, its number on the checklist, a resource as `vale`, or a resource in one step as `step <N> vale`. The resources are notion search, slack search, full style pass, vale, and jev judge; the last three are all in the pipeline's "Do the style pass" step, which comes after the Gemini review. Every experiment also skips the pipeline's "Hand off for merge" step, because an experiment branch is never merged, and its "Report the effort" step, because `effort.py` measures a merged PR.

The pipeline's "Claude grades the draft blind" and "Frances grades the final draft" steps are the measurement, so an experiment doesn't skip them. To leave out the style work, skip the "Do the style pass" step's resources rather than the step, so your grade of the final draft in that step still runs. A checklist from before the style pass moved names it as `step 5 full style pass`; that skip no longer covers the style pass step, so rename it with that step's number. If the experiment reuses a step's output from the main run rather than redoing it, such as the settled config from "Upload the extractor", propose that step as a skip with `reused <file>` as the reason. Only Frances chooses what's skipped.

## Step 3 — Create the branch and worktree

Branch from where the main run started, so both runs draft from the same docs: `origin/v0` while the main run's docs PR is open, or the commit before its merge, `<merge-commit>^`, once it's merged. Either way, `git diff origin/v0...HEAD -- docs/` in the worktree shows only the run's own changes, because the merge base is that starting point. Name the branch `<docs-branch>-run-<label>`. Create it as `CLAUDE.md` describes for worktrees:

```
git -C "$DOCS_DIR" fetch origin v0
git -C "$DOCS_DIR" worktree add ../sensible-docs-<docs-branch>-run-<label> -b <docs-branch>-run-<label> <base>
```

Add the worktree path to `permissions.additionalDirectories` in the main checkout's `.claude/settings.json`, and don't commit that file there.

## Step 4 — Write the marker and start the checklist

In the worktree, write `.claude/experiment-run.json`:

```json
{"label": "<label>", "docs_pr": <docs-pr>, "branch": "<docs-branch>-run-<label>",
 "note": "<the note>", "skipped": ["<what>: <reason>", "..."]}
```

`docs_pr` is the main run's docs PR, a number, and `skipped` holds the same `<what>: <reason>` items as the checklist below. The scripts refuse a marker on any branch but its own, and a save from the worktree for another PR.

Copy `.claude/skills/pipeline-for-pr/checklist-template.md` to `.claude/sessions/<session-name>-run-<label>/checklist.md`, so the run has its own session folder, and fill the header:
- `Docs branch:` the experiment branch.
- `Docs PR:` the main run's docs PR, whose number the records are kept under.
- `Experiment run:` the label.
- `Experiment note:` the note.
- `Skipped on purpose:` one `- <what>: <reason>` line for each skip from Step 2, under it.

Write `.claude-session` at the worktree root as `CLAUDE.md` describes. Commit the marker, the checklist, and `.claude-session` together, check `gh pr view --json state,mergeCommit` as the repo's rules require before a push, and push the branch with `git push -u origin <branch>`. Don't open a PR: experiment branches aren't for review or merge, which keeps the marker off `v0`, and the comparison is in the records. If Frances adds or drops a skip later, change the checklist and the marker in the same commit; the evidence check compares them.

## Step 5 — Run the pipeline

`cd` into the run's worktree, and follow `.claude/skills/pipeline-for-pr/SKILL.md` from its first step there, with its "Experiment runs" section. Run every command from the worktree, with no run label: each save prints a line naming the run it saves to, which should be the run's label. If a save names the main run instead, stop and tell Frances; don't edit the private repo to move it.

## Step 6 — Compare

Once Frances has graded the run in "Frances grades the final draft", compare it with the main run, from the run's worktree:

```
python3 scripts/docs_pr_metrics/draft_grade.py compare <docs-pr>
```

From anywhere, name the runs: `compare <docs-pr> --run <label>` for the main run against one run, or `--run <label-a> --run <label-b>` for two runs. It prints each run's note and skips, then each question's grades per grader side by side, with your last iteration as `claude-final`, so runs with different numbers of revisions line up. A run Frances hasn't graded shows `hidden` for every grade, as `list` shows nothing of it, so never compare to show her grades before she has given hers. `draft_grade.py list --run <label>` shows one run's deltas from her grades.

## Step 7 — End the experiment

The experiment ends when the pipeline's "Extract testable claims" and "Add tests" steps are done or skipped, or when Frances says it's over. Report the label, the branch, the checklist, and the comparison. Commit the checklist and push.

Keep everything unless Frances asks otherwise: the records stay in the private repo, and the branch stays pushed, marker and all. Ask whether to remove the worktree; if she says yes, remove it with `git worktree remove`, keep the branch, and remove its path from `additionalDirectories`. Don't delete a record, a branch, or a session folder she didn't ask to delete. If she asks to discard a run, list what would go, the record files and the branch, and delete only what she confirms.
