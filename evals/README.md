# Evals

Rubrics and datasets for grading docs and the tooling that writes them. A script or skill that runs an eval reads it from here, so editing a rubric changes what the next grading asks. Grades and results go to the private repo `fscelliott/sensible-docs-private`, or to the eval's own results folder, not here.

| Eval | Grades | Run by |
| --- | --- | --- |
| [rubric_eval_1st_draft.md](rubric_eval_1st_draft.md) | A docs PR's draft: Claude blind and after each revision, then Frances last | the `grade-draft` skill, `scripts/docs_pr_metrics/draft_grade.py` |
| [rubric_doc_comparison.md](rubric_doc_comparison.md) | Two versions of one docs section, question by question | by hand, into the work's session folder |
| [mcp-search/](mcp-search/) | Whether the docs MCP search returns the right pages for 30 questions | the `mcp-search-eval` skill |

## Evals that live elsewhere

Their tools read them from fixed paths, so they stay put.

| Eval | Where | Grades |
| --- | --- | --- |
| Testable-claim criteria | `.claude/skills/extract-testable-claims/criteria.md`, `cases.yaml` | Which doc claims are worth a test, scored by `score_claims.py` |
| Skill routing requests | `style-rules/skill-requests.yaml` | Whether skill descriptions route requests to the right skill (`scripts/style/skill_overlap.py`) |
| Judgment-rule calibration | `style-rules/judgment/`, `style-rules/corpus-*.tsv` | How well the Jev judge's verdicts match Frances's (`scripts/style/calibrate.py`) |
| Effort size scale | `.claude/skills/effort-report/SKILL.md` | How much effort a PR took Frances, as a t-shirt size |
| Feature difficulty scale | `.claude/skills/effort-report/SKILL.md` | How hard a PR's feature was to document, apart from the effort, as a t-shirt size |
| Skill test cases | `.claude/skills/*/evals/evals.json` | Each skill's behavior, in skill-creator's format |
