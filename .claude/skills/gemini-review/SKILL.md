---
name: gemini-review
description: Have Gemini review a docs PR's draft as an antagonistic outside judge, on the first-draft rubric, and revise from its feedback in rounds that run on their own. A fixed script gives Gemini the rubric, the changed pages and their diff, the engine PR, and llms.txt, plus read-only tools to read repo files and PRs; Gemini makes the case against the draft on each question, grades it, and, for each failing question, quotes the line, states the problem, and states what a fix must achieve, without wording or house style. Claude writes the fix, answers every feedback item, commits, grades the revision again with grade-draft, and runs the next round, until a round passes or 3 have run, a hard cap, without stopping for Frances. The "Gemini review" step of pipeline-for-pr, after Claude's blind grade and before the style step. Invoke when Frances asks for Gemini's review of a docs draft, or for Gemini to grade or critique a draft and send it back. Not for Claude's or Frances's grades; grade-draft does those.
argument-hint: "<docs-pr-number> <engine-pr-number>"
---

Gemini is the outside judge of your writing, and its prompt tells it to assume the draft has problems. You don't choose what it sees: `scripts/gemini_review/review.py` assembles the seed pack and runs Gemini's tool calls. Your part is to revise honestly from its feedback, grade each revision, and say where Gemini is wrong.

Gemini judges what the draft says, not how: its prompt tells it to leave house style alone, and to state what a fix must achieve rather than the words. You write the words. In a pipeline run, house style is settled after the review, in `pipeline-for-pr`'s style pass step.

The review runs on its own: don't stop for Frances between rounds, even in an attended run. She grades the final draft after the style step, with `grade-draft frances`, so until she has saved her grades, keep every grade out of every reply, and don't summarize Gemini's feedback to her.

`review.py` checks the grades `grade-draft` saved in the same record, `draft-grades/records/pr-<N>.json` in the private repo `fscelliott/sensible-docs-private`. Round 1 needs your blind iteration 0. Round `k` > 1 needs your iteration `k - 1`, your grade of the revision. No round runs once Frances has graded. It saves Gemini's grades under the record's `gemini` key, never replaces a saved round, and prints only the round, pass or fail, the feedback file's path, and how long the round took and the tokens it used. Never read Gemini's grades from the record.

## Step 1 — Run a round

First run `scripts/gemini_review/login.sh check`. If the login has expired, run `login.sh start`, give Frances the URL, and pass her code on with `login.sh finish <code>`, as the "Check the Gemini login" section of pipeline-for-pr says. Then run the round.

From the docs worktree, run:

```bash
python3 scripts/gemini_review/review.py <docs-pr> --engine-pr <engine-pr> --round <k>
```

Start at round 1. The script finds the worktree from the docs PR's branch and the session folder from the pipeline checklist; outside a pipeline run, pass `--worktree` and `--session-dir`. In an experiment run, add `--run <label>`: the script then reads and writes the run's record, and finds the run's `<branch>-run-<label>` worktree and its checklist. It writes the feedback file, `.claude/sessions/<run>/gemini-review-round-<k>.md`. Exit 0 means the round passed, 1 that it failed, 2 that the script refused the round and says why, and 3 that Gemini's reply never matched the schema or the call failed. On 3, no feedback file is written; rerun the same round once, and if it fails again, stop and tell Frances.

Read the feedback file in full. Its header says how many tool calls Gemini made, whether it read the brief, and whether the script had to nudge it to investigate; if it made no tool calls, the file says so, and its items rest on the seed pack alone. If the round passed, or round 3 failed, go to Step 5.

## Step 2 — Revise and answer every item

Each item in the feedback file has an id, such as `round-1-example-1`, a quoted line, the problem, and what a fix must achieve. Write the fix in your own words, in house style; if an item is marked as quoting wording, don't use that wording. Items under "Questions Gemini couldn't fully judge" and "Disagreements with the brief" have ids too. Answer every id in `.claude/sessions/<run>/gemini-review-round-<k>-response.md`, one section each:

```markdown
### round-1-example-1

Changed: replaced the invented loan scenario with the lender use case from the brief (commit 1a2b3c4)

### round-1-gaps-1

Disagree: the page already links the prerequisite, in "Before you begin", line 12. The engine PR adds no new setup step.
```

`Changed:` names what you changed and the commit that has it. `Disagree:` says why, with evidence: a line in the draft, the engine PR's diff, the brief, or a test result. You may disagree, but not without a reason Frances can check. Check Gemini's claims about the feature against the engine PR before you act on them, because Gemini can be wrong too: it has called a deliberate misspelling in an error example a typo, and quoted lines that aren't in the draft. If a quote is marked as not verbatim in the draft, find the line it means, and if there's none, disagree. When you disagree, change nothing in the draft to placate the item.

In a pipeline run, don't do the full style pass on each revision: the style step does it once, after the review. Outside a pipeline run, do the full style pass `CLAUDE.md` requires once the review ends, before you push. Commit the revision first, so its hash can go in the response, then commit the response file on the docs branch, and push.

## Step 3 — Grade the revision

Read `.claude/skills/grade-draft/SKILL.md` in full and follow its `claude` invocation with `--iteration <k>`, where `k` is the round you just answered, on the commit you revised. Grade the revision fresh, as that skill says, not from Gemini's grades or your earlier ones.

## Step 4 — Run the next round

Run Step 1 with the next round number. `review.py` won't run it until the previous round's response answers every id, a docs commit has landed since that round, and your iteration for that round is saved, of the commit under review or a commit after the previous round's. Gemini sees its previous feedback and your response, and is told to hold you to any item you disagreed with unless your evidence holds up.

## Step 5 — Stop

Stop after a round passes, or after round 3 fails. Don't revise from round 3: its feedback file says so, and Frances sees its items after she grades. Three rounds is a hard cap: `review.py` refuses a fourth, and no flag or environment variable raises it.

Report the round count, the feedback and response files, the commits, your iterations by number and commit, the timing lines `review.py` printed, with their tokens, and each round's tool-call count and whether Gemini read the brief, so Frances can see what the review costs and whether Gemini investigated. Leave out every grade and Gemini's feedback. In a pipeline run, go on to the next step, the style step, without stopping.
