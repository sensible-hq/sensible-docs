---
name: gemini-review
description: Have Gemini review a docs PR's draft as an antagonistic outside judge, on the first-draft rubric, and revise from its feedback in rounds. A fixed script gives Gemini the rubric, the changed pages and their diff, the engine PR, and llms.txt, plus read-only tools to read repo files and PRs; Gemini makes the case against the draft on each question, grades it, and gives quoted feedback with fixes for each failing question. Claude revises, answers every feedback item, and runs the next round, until a round passes or 3 have run, then stops for Frances. The "Gemini review" step of pipeline-for-pr, after the "Grade the draft" step. Invoke when Frances asks for Gemini's review of a docs draft, or for Gemini to grade or critique a draft and send it back. Not for Claude's own blind grades; grade-draft does that.
argument-hint: "<docs-pr-number> <engine-pr-number>"
---

Gemini is the outside judge of your writing, and its prompt tells it to assume the draft has problems. You don't choose what it sees: `scripts/gemini_review/review.py` assembles the seed pack and runs Gemini's tool calls. Your part is to revise honestly from its feedback, and to say where it's wrong.

`review.py` refuses to run until your blind grades and Frances's grades of the PR are saved with `grade-draft`, so Gemini's review can't color either. It saves Gemini's grades to `draft-grades/records/pr-<N>.json` in the private repo `fscelliott/sensible-docs-private`, under the `gemini` key, and prints only the round, pass or fail, the feedback file's path, and how long the round took. Never read Gemini's grades from the record, and never show them in a reply.

## Step 1 — Run a round

From the docs worktree, run:

```bash
python3 scripts/gemini_review/review.py <docs-pr> --engine-pr <engine-pr> --round <k>
```

Start at round 1. The script finds the worktree from the docs PR's branch and the session folder from the pipeline checklist; outside a pipeline run, pass `--worktree` and `--session-dir`. It writes the feedback file, `.claude/sessions/<run>/gemini-review-round-<k>.md`. Exit 0 means the round passed, 1 that it failed, 2 that the script refused the round and says why, and 3 that Gemini's reply never matched the schema or the call failed. On 3, no feedback file is written; rerun the same round once, and if it fails again, stop and tell Frances.

Read the feedback file in full. If the round passed, go to Step 4.

## Step 2 — Revise and answer every item

Each item in the feedback file has an id, such as `round-1-example-1`, a quoted line, the problem, and a suggested fix. Items under "Questions Gemini couldn't fully judge" and "Disagreements with the brief" have ids too. Answer every id in `.claude/sessions/<run>/gemini-review-round-<k>-response.md`, one section each:

```markdown
### round-1-example-1

Changed: replaced the invented loan scenario with the lender use case from the brief (commit 1a2b3c4)

### round-1-gaps-1

Disagree: the page already links the prerequisite, in "Before you begin", line 12. The engine PR adds no new setup step.
```

`Changed:` names what you changed and the commit that has it. `Disagree:` says why, with evidence: a line in the draft, the engine PR's diff, the brief, or a test result. You may disagree, but not without a reason Frances can check. Check Gemini's claims about the feature against the engine PR before you act on them, because Gemini can be wrong too. If a quote is marked as not verbatim in the draft, find the line it means.

Before you commit a revision, do the full style pass `CLAUDE.md` requires for a docs change. Commit the revision first, so its hash can go in the response, then commit the response file on the docs branch, and push.

## Step 3 — Run the next round

Run Step 1 with the next round number. `review.py` won't run it until the previous round's response answers every id and a docs commit has landed since that round. Gemini sees its previous feedback and your response, and is told to hold you to any item you disagreed with unless your evidence holds up.

## Step 4 — Stop

Stop after a round passes, or after round 3 fails. A round 3 that fails stops the run for Frances, even in an unattended pipeline run: report the feedback files and your responses, say which items are still in dispute, and ask her whether to accept the draft as it stands or revise it herself. Her decision goes in the pipeline checklist. Don't run a fourth round on your own; `review.py` refuses it.

Report the round count, whether the last round passed, the feedback and response files, the commits, and the timing lines `review.py` printed, so Frances can see how much time the review adds, but not Gemini's grades.
