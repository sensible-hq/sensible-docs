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

## Experiment runs

An experiment run re-runs pipeline skills on a PR that already has a main run, under a label, such as `no-style-pass`. The `experiment-run` skill sets it up. `scripts/docs_pr_metrics/runs.py` holds the rules the three scripts that save share.

**Which run a save goes to.** The run travels with the worktree, so no skill passes a label. The experiment-run skill commits a marker, `.claude/experiment-run.json`, on the experiment's own branch, which never merges:

```json
{"label": "no-style-pass", "docs_pr": 885, "branch": "docs-885-run-no-style-pass",
 "note": "does the full style pass help the first draft?", "skipped": ["step 8 full style pass: the control"]}
```

`draft_grade.py` and `effort.py` read the marker in the worktree they run in; `review.py` reads it in the docs worktree it finds, which is the one it runs in when that one holds a marker. A marker means that run; no marker means the main run. Every save prints one line naming the run and where it came from, and a save to the main run also names any other worktree that holds a run of the same PR. `--run <label>`, or `--run main`, overrides the marker, for `list` and `compare` from anywhere and for tests; a flag and a marker that disagree are refused. A marker on any branch but the one it names, or read by a save for another PR, is refused too, so a marker merged somewhere by mistake can't send records to a run. A marker rather than a flag on each command, because every skill that saves would have to know about experiments, and one forgotten flag would file a grade under the main run.

**Where the records go.** The main run's records stay where they are, `records/pr-<N>.json`, and nothing a run saves touches them. A run's records go in a folder per label, `records/runs/<label>/pr-<N>.json`, in both `draft-grades/` and `docs-effort/`. A folder per label, rather than a sibling file such as `pr-<N>.run-<label>.json`, groups an experiment's records across PRs, so a run like `no-gemini` on several PRs reads as one folder, and keeps the `records/pr-*.json` globs of older copies of the scripts, in worktrees branched before this change, from reading a run's record as the main run's.

**What a run's record carries.** Everything a main record does, plus a `run` object:

```json
"run": {"label": "no-style-pass", "started": "2026-12-10T18:00:00+00:00",
        "note": "does the full style pass help the first draft?",
        "skipped": ["step 8 full style pass: the control", "step 12: an experiment branch is never merged"]}
```

The note and the skips come from the marker on the save that starts the record, Claude's iteration 0 for a grade record or the report for an effort record. The note never changes after: a save whose marker has another note is refused. A later save adds any new skip from the marker, and never drops one. A record started with `--run` and no marker has an empty note until a save from the marked worktree fills it. The main run's record gets no `run` object.

**Refusals.** Each rule above applies within the run's record, so a run's iteration 0 is blind to its own Gemini rounds, not the main run's, and Frances can grade each run once. Nothing is refused across runs.

**list and compare.** `list` has a `run` column after `pr`, and `--run <label>`, repeatable, keeps only the runs named; `main` names the main run. `compare <N>` from a marked worktree sets the main run beside the worktree's run; `compare <N> --run <a>` sets the main run beside run `a` from anywhere, and `compare <N> --run <a> --run <b>` two runs: each run's note and skips, then one row per question per grader, with each run's grade in its own column: Frances's, Claude's last iteration as `claude-final`, which lines up runs with different numbers of revisions, each of Claude's iterations, each Gemini round, and the guess. A run Frances hasn't graded shows `hidden` for every grade, the rule `list` follows, so `compare` never shows a grade before she has given hers in that run. Commit messages to the private repo name the run, as `#885 (run no-style-pass): Claude graded iteration 0 of the draft`.

