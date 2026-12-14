# pipeline-2

Session: `pipeline-2`, ID `1c1a3c3b-a528-4ba3-8514-5a75e57cd2cd`. Continues `.claude/sessions/pipeline-tooling/handoff.md` (in the main checkout).

## Effort report: satisfaction with the whole pipeline run

Branch `effort-satisfaction`, stacked on `feature-difficulty` (#892).

- [x] `effort.py verdict ... --satisfaction <0-1>` saves Frances's satisfaction with the whole experience; 0.7 or above passes. Claude doesn't guess it.
- [x] The report and `list` show it, with pass or fail, and a rerun keeps it.
- [x] effort-report skill asks for it with her two sizes; design doc has a "Satisfaction" section.
- [x] Tests: `scripts/docs_pr_metrics/test` passes.
- [x] PR opened by the docs bot, based on `feature-difficulty`: #897.
