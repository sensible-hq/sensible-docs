---
name: experiment-run
description: Set up and run an experiment run of pipeline-for-pr, which re-runs pipeline skills on an engine or docs PR that already has a main run, under a label, and keeps every result apart from the main run's in the private repo. Confirms the label, records what the experiment changes and skips on purpose, creates its own branch and worktree off the main run's starting point, starts its checklist, passes the label to every script that saves, and compares its grades with the main run's or another run's. Invoke when Frances says she's running an experiment, a control, or a re-run on a PR the pipeline already ran, such as "rerun 3609 without the style pass as an experiment". Not for a PR's first run; pipeline-for-pr does that.
argument-hint: "<engine-or-docs-pr-number> [what the experiment changes]"
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`. See `.claude/repos.md`.

An experiment run re-runs pipeline skills on a PR whose main run already exists, to see what a change does to the result. Its grades go to `draft-grades/records/runs/<label>/pr-<N>.json` in the private repo, beside the main run's `records/pr-<N>.json`, which nothing in the run touches; an effort report, if one runs, goes to `docs-effort/records/runs/<label>/pr-<N>.json` the same way. Every refusal in `draft_grade.py` and `review.py`, such as no Claude grade after Frances's, applies within the run, so a run never collides with the main run or another run. The label module is `scripts/docs_pr_metrics/runs.py`.

Once Frances says she's running an experiment, everything in the conversation runs in experiment mode until she says the experiment is over.

## Step 1 — Find the main run

Parse **$ARGUMENTS**: a PR number, then what the experiment changes. If the number is an engine PR, find its docs PR:

```
gh pr list --repo "$DOCS_REPO" --state all --search "sensible#<engine-pr>" --json number,title,state,headRefName,mergeCommit
```

If it's a docs PR, read the engine PR from its body. The experiment's records are kept under the main run's docs PR number, so if the main run has no docs PR yet, stop and tell Frances. Find the main run's checklist, a `.claude/sessions/*/checklist.md` headed `# Checklist: pipeline for sensible#<engine-pr>` with no experiment label, on the docs branch or in its worktree, and read it.

## Step 2 — Confirm the label and the changes

Propose a label from what she said, a slug of lowercase letters, digits, and single hyphens, such as `no-style-pass`. Check the run is new for this PR: `$DOCS_EFFORT_DIR/../draft-grades/records/runs/<label>/pr-<docs-pr>.json` doesn't exist. Then confirm in one line, and let her rename it or change the list:

> Experiment `no-style-pass` on sensible#3609 (docs #885): skips the full style pass in step 8. Steps 12 and 13 are skipped, as in every experiment. OK?

Record what the experiment changes in two parts:
- **The note**: what the experiment tests, in her words, such as "does the full style pass help the first draft?". A change that isn't a skip, such as a different brief, goes here.
- **The skips on purpose**: each step or resource the run leaves out as a control, with the reason. Name a step as `step 7`, a resource as `vale`, or a resource in one step as `step 8 vale`. The resources are notion search, slack search, full style pass, vale, and jev judge; the last three are all in step 8, the style pass, which comes after the Gemini review. Every experiment also skips step 12, because an experiment branch is never merged, and step 13, because `effort.py` measures a merged PR.

Steps 6 and 9, Claude's blind grade and Frances's grades, are the measurement, so an experiment doesn't skip them. To leave out the style work, skip step 8's resources rather than step 8, so your grade of the final draft in step 8 still runs. A checklist from before the style pass moved names it as `step 5 full style pass`; that skip no longer covers step 8, so rename it. If the experiment reuses a step's output from the main run rather than redoing it, such as the settled config from step 2, propose that step as a skip with `reused <file>` as the reason. Only Frances chooses what's skipped.

## Step 3 — Create the branch and worktree

Branch from where the main run started, so both runs draft from the same docs: `origin/v0` while the main run's docs PR is open, or the commit before its merge, `<merge-commit>^`, once it's merged. Name the branch `<docs-branch>-run-<label>`, which `review.py` looks for. Create it as `CLAUDE.md` describes for worktrees:

```
git -C "$DOCS_DIR" fetch origin v0
git -C "$DOCS_DIR" worktree add ../sensible-docs-<docs-branch>-run-<label> -b <docs-branch>-run-<label> <base>
```

Add the worktree path to `permissions.additionalDirectories` in the main checkout's `.claude/settings.json`, and don't commit that file there.

## Step 4 — Start the checklist

In the worktree, copy `.claude/skills/pipeline-for-pr/checklist-template.md` to `.claude/sessions/<session-name>-run-<label>/checklist.md`, so the run has its own session folder, and fill the header:
- `Docs branch:` the experiment branch.
- `Docs PR:` the main run's docs PR, whose number the records are kept under.
- `Experiment run:` the label.
- `Experiment note:` the note.
- `Skipped on purpose:` one `- <what>: <reason>` line for each skip from step 2, under it.

Write `.claude-session` at the worktree root as `CLAUDE.md` describes. Commit both, check `gh pr view --json state,mergeCommit` as the repo's rules require before a push, and push the branch with `git push -u origin <branch>`. Don't open a PR: experiment branches aren't for review, and the comparison is in the records.

## Step 5 — Run the pipeline

Follow `.claude/skills/pipeline-for-pr/SKILL.md` from step 1 in the run's worktree, with its "Experiment runs" section. Every `draft_grade.py`, `review.py`, and `effort.py` command carries the label, after the subcommand and the PR number:

```bash
python3 scripts/docs_pr_metrics/draft_grade.py claude <docs-pr> --run <label> --iteration 0 --commit <sha> <page>... <<'EOF'
...
EOF
```

Prefer `--run`: the grading skills allow commands that start with `python3`. `DOCS_EVAL_RUN=<label>` at the start of the same command works too, but shell state doesn't carry from one command to the next, so it goes in each. The save that starts the run's record, Claude's iteration 0, also takes `--run-note "<the note>"` and one `--skip "<what>: <reason>"` for each skip, so the record carries what the run is. The scripts refuse a run's first save without a note, and a later save that would change it.

`review.py` finds the run's worktree and its checklist by the label. If it can't, pass `--worktree` and `--session-dir`.

## Step 6 — Compare

Once Frances has graded the run in step 9, compare it with the main run, or with another run:

```
python3 scripts/docs_pr_metrics/draft_grade.py compare <docs-pr> --run <label>
python3 scripts/docs_pr_metrics/draft_grade.py compare <docs-pr> --run <label-a> --run <label-b>
```

It prints each run's note and skips, then each question's grades per grader side by side, with your last iteration as `claude-final`, so runs with different numbers of revisions line up. A run Frances hasn't graded shows `hidden` for every grade, as `list` shows nothing of it, so never compare to show her grades before she has given hers. `draft_grade.py list --run <label>` shows one run's deltas from her grades.

## Step 7 — End the experiment

The experiment ends when step 11 is done, or when Frances says it's over. Report the label, the branch, the checklist, and the comparison. Commit the checklist and push.

Keep everything unless Frances asks otherwise: the records stay in the private repo, and the branch stays pushed. Ask whether to remove the worktree; if she says yes, remove it with `git worktree remove`, keep the branch, and remove its path from `additionalDirectories`. Don't delete a record, a branch, or a session folder she didn't ask to delete. If she asks to discard a run, list what would go, the record files and the branch, and delete only what she confirms.
