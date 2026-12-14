# Design: Gemini's antagonistic review of docs drafts

## Problem

Claude writes the docs drafts and, in `grade-draft`, grades them too. A writer grading its own draft misses what it can't see. The pipeline needs an outside judge that grades every draft on the same rubric, says specifically what's wrong, and sends the draft back until it passes, without waiting on Frances, who grades the final draft last.

## Decision

Gemini, a different model family from Claude, reviews the draft in the pipeline's "Gemini review" step, step 7. The order of the grading steps:

1. Step 5, "Draft the docs": Claude writes the draft's content, without the style pass.
2. Step 6, "Claude grades the draft blind": `grade-draft claude`, iteration 0, before Gemini sees the draft.
3. Step 7, "Gemini review", a round at a time:
   1. `scripts/gemini_review/review.py` assembles the seed pack, runs Gemini with read-only tools, validates its grades, writes a feedback file, and saves the record.
   2. If round `k` fails and isn't the last, Claude revises, answers every feedback item by id, commits, grades the revision with `grade-draft claude` as iteration `k`, and runs round `k + 1`.
   3. The review stops after a round passes or 3 rounds have run. Three is a hard cap: `MAX_ROUNDS` is a constant in `review.py`, and no flag or environment variable raises it; the evidence checker holds the same cap. Nothing is revised from a failed round 3. The step doesn't stop for Frances between rounds or after, even in an attended run, because she asked for it to run on its own.
4. Step 8, "Do the style pass": the full style pass, Vale, and the Jev judge on every changed page, a commit, and Claude's grade of that commit as its last iteration.
5. Step 9, "Frances grades the final draft": `grade-draft frances`. Claude saves its guess of her grades, then she grades, without seeing any other grade first. This step stops for her in every run.

## Gemini's context

**The seed pack**, which the script assembles so Claude can't steer what Gemini sees: the rubric (`evals/rubric_eval_1st_draft.md`), the changed `docs/` pages in full and their diff against `origin/v0`, the engine PR's body and diff, `llms.txt`, and, from round 2, the previous round's feedback and Claude's response. Each part is capped at 60,000 bytes.

**The brief isn't in the seed pack.** Gemini is told each page's brief path and reads it through a tool, then says where it disagrees with it. A brief is Claude's own research, so handing it over would make Gemini grade the draft against Claude's framing.

**The nudge.** In the sensible#3609 rerun, sensible-docs#885, Gemini made no tool calls in any of its 3 rounds and never read the brief, so the investigation the antagonistic design depends on never happened. The prompt now tells it to investigate first, and if a changed page has a brief and Gemini writes its case without having read it, `review.py` sends one nudge to read the brief, the sibling pages, and the engine PR's comments before it writes. Each round records its tool-call count, whether Gemini read the brief, and whether it was nudged, under `investigation`, and the feedback file's header shows them. A round with no tool call at all, even after the nudge, is recorded and said in the feedback file, but doesn't fail: its grades still count, and Claude weighs its items knowing they rest on the seed pack alone.

**Read-only tools**, which the script runs for Gemini: read a file in the docs worktree, grep under `docs/`, list a directory, and view a PR's body, comments, or diff in `sensible-hq/sensible-docs` or `sensible-hq/sensible`. Paths can't leave the worktree, including through `..` or a symlink, and `.git/`, `.env*`, and `settings*.json` are refused. A round allows 30 tool calls and 40 model turns; each result is capped at 20,000 bytes. Every call is logged with its arguments, size, and any error.

## The prompt

Gemini is told it's an adversarial reviewer: assume the draft has problems, and make the strongest honest case against it on each rubric question before grading. It checks every claim against the engine PR, compares the draft with the docs around it, and grades each question as a calibrated probability, as `grade-draft` does. Below the rubric's pass threshold, 0.7, each question needs feedback, or a statement of what Gemini was missing to judge it.

**Problems, not prose.** Each feedback item quotes one line of a changed page verbatim, states the problem, and states what a fix must achieve, its `goal`, with no replacement wording. Gemini is told not to judge house style, wording, voice, or punctuation, because the style pass after the review does. In sensible-docs#885, Gemini's suggested wording broke house style (an em dash, "Consequently", "does not", passive voice), and Claude's answer to one false claim produced the run's one flawed sentence, which the drafting step's style checks never saw. Claude now writes every fix, and the style pass sees every revision.

The prompts, the tool declarations and the response schema live in `scripts/gemini_review/prompts/`, one file each, not in `review.py`. Its README lists what each file is and its placeholders.

## Two calls, one schema

Each round makes two kinds of calls. In the tool phase, Gemini investigates and writes its case against the draft in text. In the graded call, tools are off (`functionCallingConfig` mode `NONE`), and the reply must be JSON matching a `responseSchema`. Tested on 2026-12-09, Gemini 3.1 Flash-Lite accepted tools and a response schema in one call but then repeated the same function call on every turn, so the phases are separate.

The script validates the reply beyond the schema: one entry per rubric question, probabilities between 0 and 1, non-empty quotes, problems, and goals, and feedback or a missing-context note for every failing question. An invalid reply is sent back once with the errors. A second invalid reply fails the round with exit 3; the record gets an error entry, never a pass, and no feedback file is written. Two softer problems get the same retry but never fail the round: a quote that isn't verbatim in the changed pages, and a goal that quotes 4 or more words the draft doesn't have, which reads as proposed wording. If the retry still has one, the item is marked in the feedback file.

## Outputs

- **The record**, under the `gemini` key of `draft-grades/records/pr-<N>.json` in the private repo, beside `grade-draft`'s `claude` and `frances` keys, so one file holds every grade of a draft; the shared schema is below. A saved round is never replaced: `review.py` refuses to run a round the record already has. Each round has its number, time, model, rubric version, threshold, the reviewed commit, the grades with each case against, the feedback, what Gemini couldn't judge, its disagreements with the brief, whether it read the brief (from the tool log, not its own word), the tool-call log, the investigation record, the timing, the tokens, and pass or fail. Saved with `effort.py`'s `check_private` and `publish`. `--store` or `GEMINI_REVIEW_STORE` points it elsewhere, such as a scratch folder for a test. In an experiment run, which `review.py` knows from the marker in the docs worktree, it saves to the run's record, `records/runs/<label>/pr-<N>.json`, as `design/grade-draft/design.md` describes, and reads the checklist whose `Experiment run:` line names the label. Run from a worktree that holds a marker, the script reviews that worktree; otherwise it finds the docs PR branch's worktree, or, with `--run <label>`, the `<branch>-run-<label>` worktree.
- **The feedback file**, `.claude/sessions/<run>/gemini-review-round-<k>.md` in the docs worktree, which Claude revises from. Every item has a stable id built from the round and the question's name, such as `round-2-example-1`, `round-2-gaps-missing`, or `round-2-brief-1`. Each item gives the quote, the problem, and what a fix must achieve. Quotes that aren't verbatim in the changed pages, and goals that quote wording, are marked. The header gives the tool-call count, whether Gemini read the brief, and whether it was nudged. The file names the failing questions but carries no grades.

## The order of the grades, enforced

Frances's grades are the control, so she grades last and sees no other grade first. `review.py` reads the `claude` and `frances` keys that `grade-draft`'s `draft_grade.py` writes, and refuses:
- round 1 before Claude's iteration 0 is saved, so Gemini can't color the blind grade
- round `k` > 1 before Claude's iteration `k - 1` is saved, of the commit under review or of a docs commit after the one round `k - 1` reviewed
- any round once Frances has graded

`draft_grade.py` refuses the other half: iteration 0 once a Gemini round is saved, any grade from Claude after Frances's, and her grades before Claude's iteration 0 and guess. `--no-grade-check` skips `review.py`'s checks for a PR outside the pipeline, such as a test on a merged PR with a scratch store. The script prints only the round, pass or fail, and the feedback file's path. Gemini's grades are only in the private record.

## The shared record

`draft_grade.py` (sensible-docs#882) writes `claude` and `frances`, and `review.py` writes `gemini`, in the same file; each keeps the other's keys. This PR doesn't contain #882, so the schema is written out here and in #882's `design/grade-draft/design.md`, and a change to it changes both scripts and both files. `scripts/gemini_review/test/fixtures/record-iterations.json` was written by #882's `draft_grade.py`; a test checks it against what that script writes once both are in one branch.

```json
{
  "pr": 878,
  "rubric": "draft-grade-v2",
  "pages": ["docs/a.md"],
  "claude": {"iterations": [
    {"iteration": 0, "at": "...", "commit": "1a2b3c4d5e6f", "rubric": "draft-grade-v2", "pages": ["docs/a.md"],
     "grades": [{"q": "information architecture", "p": 0.0, "why": "..."}]},
    {"iteration": 1, "at": "...", "commit": "...", "rubric": "...", "pages": ["..."], "grades": ["..."],
     "guess": [0.0, 0.0, 0.0, 0.0, 0.0], "guess_at": "..."}
  ]},
  "gemini": {"rounds": [{"round": 1, "reviewed_commit": "...", "passed": false, "grades": [{"q": "...", "p": 0.0}]}],
             "errors": []},
  "frances": {"at": "...", "rubric": "...", "commit": "...", "grades": [0.0, 0.0, 0.0, 0.0, 0.0], "note": "..."}
}
```

`claude.iterations` is in order from 0; iteration `k` follows Gemini round `k`. A record from before iterations, such as `pr-878.json` and `pr-879.json`, holds one grade under `claude` as `{"at", "rubric"?, "grades", "guess"}` with no commit. Both scripts read it as iteration 0; `review.py` leaves it as it is, and `draft_grade.py` rewrites `claude` in the new form when it saves the next iteration.

## The protocol, enforced twice

`review.py` refuses round `k` unless round `k-1` failed, Claude's iteration `k-1` is saved as above, its response file answers every id with `Changed:` and a commit or `Disagree:` and a reason, a docs commit has landed since the round's reviewed commit, and `docs/` has no uncommitted changes. It refuses a round after a pass and past round 3. The pipeline's `review_rounds` evidence check reads the same files and applies the same rules, its `regrades` check finds Claude's grade of each revision in the transcript between two rounds, and the steps after the review are gated on it; see `design/pipeline-step-evidence/design.md`.

## Timing

Each round's record has a `timing` object: the round's total seconds, the seconds spent waiting on Gemini and the number of calls, the seconds and number of tool calls, the rest (setup, git, gh and saving), and, from round 2, the seconds since the previous round ended, which is mostly Claude revising and grading the revision. Each tool call in the log carries its own seconds. Each round also has a `usage` object: the prompt, response, thoughts, and total tokens from each call's `usageMetadata`, summed across the round's calls. `review.py` prints one line per round with the split, the tokens, and the running totals, so the cost of the review shows in every run. A live round on sensible-docs#858 took 16 seconds: 14 waiting on Gemini over 4 calls and 1 in tools over 2 calls.

## Limits

- Gemini can be wrong. Claude may disagree with an item, with evidence, and Gemini sees the disagreement in the next round. Neither model settles a dispute that survives round 3; Frances does, after she has graded.
- Pass or fail isn't a grade, but it hints at one. `review.py` prints it, and the feedback files that say it are in the session folder on the docs branch, so Frances can see them before she grades if she looks. The pipeline's reports and evidence blocks don't say it.
- Calls use the local gcloud login, so the review runs only on a machine where `gcloud auth application-default login` has run. CI or a cloud agent would need a service account.
- The default model, `gemini-3.1-flash-lite`, is the cheapest Gemini model. A stronger model is a `GEMINI_MODEL` setting away, at a higher cost per round.
- The rubric comes with `grade-draft` in sensible-docs#882. Until that merges, pass `--rubric`.
