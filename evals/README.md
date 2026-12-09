# Evals

Rubrics for grading docs and the tooling that writes them. Each rubric is a template here; the scripts that run it read its questions from the file, so editing a rubric changes what the next grading asks. Grades go to the private repo `fscelliott/sensible-docs-private`, not here.

| Rubric | Grades | Run by |
| --- | --- | --- |
| [rubric_eval_1st_draft.md](rubric_eval_1st_draft.md) | A docs PR's first draft, Claude blind and then Frances | the `grade-draft` skill, `scripts/docs_pr_metrics/draft_grade.py` |

For comparing two versions of one section line by line, see `.claude/style-guide/doc-comparison-rubric.md`.
