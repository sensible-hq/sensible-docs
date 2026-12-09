# Design: Gemini's antagonistic review of docs drafts

## Problem

Claude writes the docs drafts and, in `grade-draft`, grades them too. A writer grading its own draft misses what it can't see, and Frances's blind grades come late, after the draft is written. The pipeline needs an outside judge that grades every draft on the same rubric, says specifically what's wrong, and sends the draft back until it passes.

## Decision

Gemini, a different model family from Claude, reviews the draft after the "Grade the draft" step, as the pipeline's "Gemini review" step. The first draft is graded blind by Claude and by Frances as Claude wrote it, and only then does Gemini's review change it. Each round:

1. `scripts/gemini_review/review.py` assembles the seed pack, runs Gemini with read-only tools, validates its grades, writes a feedback file, and saves the record.
2. If the round fails, Claude revises, answers every feedback item by id, commits, and runs the next round.
3. The review stops after a round passes, or after round 3 fails, when the run stops for Frances, even in an unattended run.

## Gemini's context

**The seed pack**, which the script assembles so Claude can't steer what Gemini sees: the rubric (`evals/rubric_eval_1st_draft.md`), the changed `docs/` pages in full and their diff against `origin/v0`, the engine PR's body and diff, `llms.txt`, and, from round 2, the previous round's feedback and Claude's response. Each part is capped at 60,000 bytes.

**The brief isn't in the seed pack.** Gemini is told each page's brief path and reads it through a tool if it wants it, then says where it disagrees with it. A brief is Claude's own research, so handing it over would make Gemini grade the draft against Claude's framing.

**Read-only tools**, which the script runs for Gemini: read a file in the docs worktree, grep under `docs/`, list a directory, and view a PR's body, comments, or diff in `sensible-hq/sensible-docs` or `sensible-hq/sensible`. Paths can't leave the worktree, including through `..` or a symlink, and `.git/`, `.env*`, and `settings*.json` are refused. A round allows 30 tool calls and 40 model turns; each result is capped at 20,000 bytes. Every call is logged with its arguments, size, and any error.

## The prompt

Gemini is told it's an adversarial reviewer: assume the draft has problems, and make the strongest honest case against it on each rubric question before grading. It checks every claim against the engine PR, compares the draft with the docs around it, and grades each question as a calibrated probability, as `grade-draft` does. Below the rubric's pass threshold, 0.7, each question needs feedback that quotes the draft's line and gives a concrete fix, or a statement of what Gemini was missing to judge it.

## Two calls, one schema

Each round makes two kinds of calls. In the tool phase, Gemini investigates and writes its case against the draft in text. In the graded call, tools are off (`functionCallingConfig` mode `NONE`), and the reply must be JSON matching a `responseSchema`. Tested on 2026-12-09, Gemini 3.1 Flash-Lite accepted tools and a response schema in one call but then repeated the same function call on every turn, so the phases are separate.

The script validates the reply beyond the schema: one entry per rubric question, probabilities between 0 and 1, non-empty quotes, problems, and fixes, and feedback or a missing-context note for every failing question. An invalid reply is sent back once with the errors. A second invalid reply fails the round with exit 3; the record gets an error entry, never a pass, and no feedback file is written.

## Outputs

- **The record**, under the `gemini` key of `draft-grades/records/pr-<N>.json` in the private repo, beside `grade-draft`'s `claude` and `frances` keys, so one file holds every grade of a draft. Each round has its number, time, model, rubric version, threshold, the reviewed commit, the grades with each case against, the feedback, what Gemini couldn't judge, its disagreements with the brief, whether it read the brief (from the tool log, not its own word), the tool-call log, and pass or fail. Saved with `effort.py`'s `check_private` and `publish`. `--store` or `GEMINI_REVIEW_STORE` points it elsewhere, such as a scratch folder for a test.
- **The feedback file**, `.claude/sessions/<run>/gemini-review-round-<k>.md` in the docs worktree, which Claude revises from. Every item has a stable id built from the round and the question's name, such as `round-2-example-1`, `round-2-gaps-missing`, or `round-2-brief-1`. Quotes that aren't verbatim in the changed pages are marked. The file names the failing questions but carries no grades.

## Keeping the grades blind

Frances's grades are the control. `review.py` refuses a round until Claude's and Frances's grades for the PR are saved, so Gemini can't color either; `--no-blind-check` skips that for a PR outside the pipeline. The script prints only the round, pass or fail, and the feedback file's path. Gemini's grades are only in the private record.

## The protocol, enforced twice

`review.py` refuses round `k` unless round `k-1` failed, its response file answers every id with `Changed:` and a commit or `Disagree:` and a reason, a docs commit has landed since the round's reviewed commit, and `docs/` has no uncommitted changes. It refuses a round after a pass and past round 3. The pipeline's `review_rounds` evidence check reads the same files and applies the same rules, and the steps after the review are gated on it; see `design/pipeline-step-evidence/design.md`.

## Timing

Each round's record has a `timing` object: the round's total seconds, the seconds spent waiting on Gemini and the number of calls, the seconds and number of tool calls, the rest (setup, git, gh and saving), and, from round 2, the seconds since the previous round ended, which is mostly Claude revising. Each tool call in the log carries its own seconds. `review.py` prints one line per round with the split and the running totals, so the cost of the review shows in every run. A live round on sensible-docs#858 took 16 seconds: 14 waiting on Gemini over 4 calls and 1 in tools over 2 calls.

## Limits

- Gemini can be wrong. Claude may disagree with an item, with evidence, and Gemini sees the disagreement in the next round. Neither model settles a dispute that survives round 3; Frances does.
- Calls use the local gcloud login, so the review runs only on a machine where `gcloud auth application-default login` has run. CI or a cloud agent would need a service account.
- The default model, `gemini-3.1-flash-lite`, is the cheapest Gemini model. A stronger model is a `GEMINI_MODEL` setting away, at a higher cost per round.
- The rubric comes with `grade-draft` in sensible-docs#882. Until that merges, pass `--rubric`.
