# Design: grading docs drafts

## Problem

Claude writes the docs drafts, and Gemini reviews them, but Frances's judgment is what the docs have to meet. To learn where Claude's and Gemini's judgment differs from hers, every grade of a draft has to be saved on the same rubric, and her grade has to be given without seeing any other.

## The order

In `pipeline-for-pr`:

1. Claude writes the draft.
2. Claude grades it blind, as iteration 0 (`grade-draft claude`).
3. Gemini reviews it, a round at a time (`gemini-review`, in sensible-docs#883). After a round that fails, Claude revises, answers every feedback item, commits, and grades the revised draft as iteration `k`, where `k` is the round it answered. The review ends when a round passes or 3 rounds have run, and doesn't stop for Frances.
4. Claude saves its guess of Frances's grades, and Frances grades the final draft (`grade-draft frances`). This always stops for her.

Frances grades last so that her grades are the control. Nothing prints a grade before she has saved hers: `draft_grade.py` and `review.py` print none, and the skills keep grades out of replies, commits, and committed files.

## What the scripts refuse

`draft_grade.py`:
- an iteration that isn't the next one, so no iteration replaces another
- iteration 0 once the record has a Gemini round, because it wouldn't be blind
- any grade or guess from Claude after Frances has graded
- a second guess on the same iteration
- Frances's grades before Claude's iteration 0 and a guess are saved, and a second set of hers

`review.py`, in sensible-docs#883:
- round 1 before Claude's iteration 0 is saved
- any round after Frances has graded
- round `k` > 1 before Claude's iteration `k - 1` is saved, of the commit under review or of a docs commit after round `k - 1`'s

## The record

One file per docs PR, `draft-grades/records/pr-<N>.json` in the private repo `fscelliott/sensible-docs-private`. `draft_grade.py` writes `claude` and `frances`; `review.py` writes `gemini`. Each keeps the other's keys. The schema is shared, so a change to it changes both scripts, this file, and `design/gemini-review/design.md`.

```json
{
  "pr": 878,
  "rubric": "draft-grade-v2",
  "pages": ["docs/a.md"],
  "claude": {
    "iterations": [
      {"iteration": 0, "at": "2026-12-09T20:00:00+00:00", "commit": "1a2b3c4d5e6f", "rubric": "draft-grade-v2",
       "pages": ["docs/a.md"], "grades": [{"q": "information architecture", "p": 0.0, "why": "..."}]},
      {"iteration": 1, "at": "...", "commit": "...", "rubric": "...", "pages": ["..."], "grades": ["..."],
       "guess": [0.0, 0.0, 0.0, 0.0, 0.0], "guess_at": "..."}
    ]
  },
  "gemini": {
    "rounds": [{"round": 1, "at": "...", "rubric": "...", "reviewed_commit": "...", "passed": false,
                "grades": [{"q": "information architecture", "p": 0.0}]}],
    "errors": []
  },
  "frances": {"at": "...", "rubric": "...", "commit": "...", "grades": [0.0, 0.0, 0.0, 0.0, 0.0], "note": "..."}
}
```

- `claude.iterations` is in order, numbered from 0. `grades` has one entry per rubric question, in rubric order. `guess` is optional, and the latest iteration with one holds the guess `list` compares.
- `gemini.rounds` holds more per round than shown, such as feedback and timing; `design/gemini-review/design.md` lists it.
- `frances.grades` is in rubric order. `commit` is the docs commit she graded.
- `rubric` on each grade is the rubric version it was given under. `list` flags a grade whose version differs from Frances's.

**Records from before iterations.** `pr-878.json` and `pr-879.json` hold one grade under `claude`, as `{"at", "rubric"?, "grades", "guess"}`, with no commit, and `frances` with no commit. Both scripts read that `claude` as iteration 0, with the top-level `rubric` when it has none of its own. A new iteration saved to such a record rewrites `claude` in the new form, with the old grade and guess as iteration 0.

## list

`draft_grade.py list` prints one row per question per grade, for each record Frances has graded: Claude's per iteration, Gemini's per round, and the guess, each beside her grade, with the delta, whether her grade passes the rubric's threshold, and whether both grades were given under the same rubric version.
