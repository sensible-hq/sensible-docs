# Implementation: step evidence for pipeline-for-pr

The design is in `design.md` beside this file.

## Files

| File | What it does |
|---|---|
| `.claude/skills/pipeline-for-pr/evidence.yaml` | The checks for each step. Edit it when a step's skill changes what it reads, runs, or produces. |
| `scripts/pipeline/step_evidence.py` | The checker. Prints the evidence block for the current step, or `--json`, or a one-line status if the step hasn't started. Exits 0 when every check passes or the step hasn't started, 1 otherwise. A checklist outside any repo, such as a copy checked by hand, is checked against the repo the script is in. |
| `.claude/hooks/pipeline_evidence_gate.py` | The `Stop` hook. Imports the checker, and blocks a pipeline session's stop until the reply has carried the block of the current step, once it has started, and of every step ticked since the last block shown, and while a step that has begun has a failing `gate` check. |
| `.claude/settings.json` | Registers the hook under `Stop`. |
| `.claude/skills/pipeline-for-pr/SKILL.md` | Tells the agent to end each report with the block, to mark skipped steps with `Skipped:`, and to list every session's ID. |
| `.claude/skills/pipeline-for-pr/style-pass.md` | Step 8's procedure: the full style pass, Vale, the Jev judge, the commit, and Claude's grade of the styled draft. Only step 8 reads it, so its read opens step 8's window. |
| `.claude/skills/pipeline-for-pr/checklist-template.md` | The same conventions, in the checklist the checker reads. Fields the template already fills, such as step 3's draft path, don't show that a step has started. |
| `.claude/skills/update-pipeline/SKILL.md` | How to change the pipeline: audit recent runs, change these files together, and prove the change on real transcripts. |
| `scripts/pipeline/test/test_step_evidence.py` | Tests for the checker and the hook. Runs in the `Test scripts` workflow. |
| `scripts/gemini_review/review.py` | One round of the Gemini review in step 7. Writes the feedback files the `review_rounds` and `regrades` checks read, and refuses a round out of order with Claude's and Frances's grades. Its tests are in `scripts/gemini_review/test/`. |
| `.claude/skills/gemini-review/SKILL.md` | How Claude runs the rounds, answers each feedback id, and grades each revision, without stopping for Frances. |

## Running it by hand

```
python3 scripts/pipeline/step_evidence.py --checklist .claude/sessions/<session>/checklist.md
python3 scripts/pipeline/step_evidence.py --checklist <checklist> --step 3 --json
```

## Adding a check

Add an entry under the step in `evidence.yaml`. A `read` of a file that isn't the step's own skill needs `opens_window: false`, or a glob `path`, so it doesn't open the step's window. The kinds are `read`, `bash`, `tool`, `file`, `commit`, `pr_body`, `cites`, `checklist`, `review_rounds`, `regrades`, `run_marker`, and `gate`, described in `design.md`. A `gate` check makes a step wait on an earlier one, and the hook enforces it, so add one only where a later step mustn't proceed on failing evidence. A new handoff needs a field in `checklist-template.md` for the written file, a `file` check for it, and a `read` and a `cites` check in the step that consumes it. A `tool` check's `name` is a regular expression for the whole tool name, such as `mcp__\w*Notion\w*__notion-search`; find a tool's name in a session transcript's `tool_use` entries. Patterns are Python regular expressions; `{engine_pr}`, `{docs_pr}`, and `{branch}` fill in from the checklist header, escaped. In a path, `{field:Name}` fills in each path in backticks in that checklist field. A kind that doesn't exist yet needs a branch in `check()` in `step_evidence.py` and a test. Two keys apply to any check in an experiment run: `resource:` names what an experiment can skip on purpose, and `experiment_skip:` gives the reason a check doesn't apply to an experiment. A `run_marker` check, in each step that saves grades, compares the docs worktree's experiment marker with the checklist's run.

## Testing

```
cd scripts/pipeline/test && python3 -m pytest -q
```

The tests build a throwaway git repo, a checklist from the real template, and a fake transcript, then run the script and the hook as subprocesses. `gh` is a stub on `PATH`. Each test covers a way a step could be skipped and still look done: a read from an earlier step reused, a partial read, a commit from before the step, an edited evidence block, a different PR number, a script named in a heredoc, a failed review round left unanswered, a revision not graded before the next round, or a later step started while the review or Frances's grades fail.
