# update-docs-from-pr — How it works

This skill takes a pull request number from the `sensible-hq/sensible` engine repo and produces a docs PR in `sensible-docs`. It runs eight steps. Other skills refer to them by heading, not number: `pipeline-for-pr` runs the first two, then follows this skill from the step after "Identify affected docs".

---

## Step 1 — Fetch the PR and any related PRs (deterministic)

Runs two fixed `gh` commands in parallel to get the PR's metadata and full diff, then scans the PR body for references to related PRs and fetches those too. This is mechanical: the commands either succeed or fail, and the output is fixed given a PR number.

## Step 2 — Identify affected docs (non-deterministic)

Claude reads the diff and infers which doc files need updating, by searching for existing mentions of changed features and parameters and mapping the code changes to the doc taxonomy (preprocessors, methods, field types, API, and so on). This is a judgment call. The same PR could reasonably lead to different conclusions about which pages need attention. Hints passed as arguments steer this step.

## Step 3 — Read or draft the user briefs (mixed)

Looking up `.claude/briefs/brief-<slug>.md` for each affected page is deterministic. Drafting a missing brief from the template, the PR, related issues, and the existing page is generative.

## Step 4 — Load guidance (deterministic)

Claude reads every file in `.claude/style-guide/` and `.claude/preferences/editorial-preferences.md`, listing the folder rather than working from a remembered list. Whether the reads happen is checkable in the transcript.

## Step 5 — Plan the changes (non-deterministic)

Claude decides for each affected area whether to create a new page, update an existing page, or both.

## Step 6 — Create a branch and make the changes (mixed)

Worktree creation is deterministic (`git worktree add "$DOCS_DIR-<slug>" -b fe_<slug>_docs`), or the skill reuses a worktree `pipeline-for-pr` already opened. The file edits are generative: Claude writes or rewrites doc content and decides how to structure new parameters and examples.

## Step 7 — Style check before committing (mostly deterministic)

Vale runs from the CLI (`vale --minAlertLevel=warning`) on every changed `docs/` page, and errors and warnings on changed lines get fixed. The Jev judge (`scripts/style/judge.py`) checks the judgment rules and returns calibrated verdicts; fixing a `violation` is required, and the `unsure` and `review` lines take judgment. Claude then applies `revise-doc-style` to the changed lines.

## Step 8 — Commit and open a PR (deterministic)

Stages only the changed files, briefs included, commits with a fixed message format referencing the source PR, pushes the branch, and opens a docs PR as the docs bot, or pushes to the open one.

---

## Summary

| Step | Nature |
|------|--------|
| 1. Fetch PR and related PRs | Deterministic |
| 2. Identify affected docs | Non-deterministic |
| 3. Briefs: look up | Deterministic |
| 3. Briefs: draft | Non-deterministic |
| 4. Load guidance | Deterministic |
| 5. Plan the changes | Non-deterministic |
| 6. Branch creation | Deterministic |
| 6. File edits | Non-deterministic |
| 7. Vale errors and warnings, judge violations | Deterministic |
| 7. Vale suggestions, judge review lines, revise-doc-style | Non-deterministic |
| 8. Commit, push, open PR | Deterministic |

The riskiest non-deterministic steps are 2 and 5: if Claude misidentifies which docs need updating, or misreads what the engine change means, everything downstream is wrong. Review the PR diff yourself if the change is subtle.
