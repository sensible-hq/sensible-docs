# Checklist: experiment runs for the pipeline

Claude Code session name: experiment-runs (a subagent session)
Claude Code session ID: 8010802d-af68-4fa6-af5a-bc60da14fb82

Why: Frances wants to re-run pipeline skills on a PR that already has a run, as an experiment, and keep each result apart in the private repo. Every record was keyed by PR number only, so a second run was refused or collided. This is the foundation for the control runs in `.claude/sessions/pipeline-research-feature/checklist.md`: deliberate skips of a step or resource, and parallel runs compared through their records.

- [x] `scripts/docs_pr_metrics/runs.py`: slug check; record paths, `records/runs/<label>/pr-<N>.json`; the `run` object; commit messages that name the run
- [x] `draft_grade.py`: refusals within the run; a run column and `--run` filter in `list`; `compare <pr> --run a [--run b]`, hiding every grade of a run Frances hasn't graded
- [x] `review.py`: the run's record, worktree, and checklist (`Experiment run:` line)
- [x] `effort.py`: the run's record; a Run column and `--run` filter in `list`
- [x] `experiment-run` skill, and two routing requests in `style-rules/skill-requests.yaml`
- [x] pipeline-for-pr: "Experiment runs" section; template fields `Experiment run:`, `Experiment note:`, `Skipped on purpose:`
- [x] `step_evidence.py` and `evidence.yaml`: skips on purpose for steps and resources, honored only in an experiment run; `run_scoped` checks of the three scripts; `experiment_skip` for step 4's PR body; the Stop hook treats a skip on purpose as passing
- [x] Notes in grade-draft, frances.md, gemini-review, effort-report, and update-pipeline; design docs updated
- [x] Unit tests, and an end-to-end dry run with Gemini faked in a scratch store
- [x] Rework, approved by Frances: the run travels with the worktree. The experiment-run skill commits `.claude/experiment-run.json` on the experiment branch; `runs.py` reads it from the worktree each script acts on, `--run` only overrides it and is refused when they disagree, and `DOCS_EVAL_RUN`, `--run-note`, and `--skip` are gone. Every save prints the run it saves to.
- [x] Rework: grade-draft, frances.md, gemini-review, and effort-report back to `v0` but for one neutral sentence each; pipeline-for-pr keeps the checklist fields, the skips, and running from the run's worktree
- [x] Rework: `run_scoped` checks replaced by one `run_marker` check in the steps that save grades; tests, evidence.yaml, and design docs updated
- [x] Rework: routing recordings regenerated for the settled descriptions, 50 files, and every stale one deleted
- [x] Rework: unit tests and the end-to-end dry run again, with no `--run` flag
- [ ] Frances reviews the PR
- [ ] Frances decides: whether `effort.py` should learn to measure an experiment branch, since experiments skip step 12 for now
- [ ] Frances decides: add the `runs/` layout to the private repo's README
