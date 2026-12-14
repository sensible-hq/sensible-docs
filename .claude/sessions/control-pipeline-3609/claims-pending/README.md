# Claims tested, waiting on approval

24 claims extracted from the Type variables draft; 16 scored `test` and all 16 hold in the docs test account (doc type `type_variables_claims`), each with a passing control. `results.json` has every test and control; `run_claims.py` reruns them with `SENSIBLE_TEST_API_KEY`.

Not yet approved: the proposed priorities (example output at 1; undefined-ref error, cycle error, and extra-keys publish failure at 2; the other 12 record only). Nothing is in `scripts/doc-detective/testable-claims/` or on the page yet.

The page moved after these runs: the claims' `page` and `line` fields point at the old `concepts/type-variables.md`, whose content is now the Type variables section of `concepts/variables.md`. Regenerate the line numbers before writing records.

Update 2026-12-14: Frances cut the worked example, so the example-output claim (`typevar_example_output`) and the definition-adds-no-output claim, which ran on that example, no longer have a page section. Drop both, or retest the second one on the syntax example, before writing records.
