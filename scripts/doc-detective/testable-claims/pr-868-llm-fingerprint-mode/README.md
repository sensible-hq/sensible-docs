# Evidence from the 2026-12-02 Fingerprint Mode claim tests

The evidence records in this folder (`*.json`; shape: `scripts/doc-detective/schemas/evidence.schema.json`) are the claims from `extract-testable-claims` on sensible-hq/sensible-docs#868, which documents sensible-hq/sensible#3215 (strict Fingerprint Mode in LLM-segmented portfolios). Every run was an `extract_from_url` portfolio extraction on production (`https://api.sensible.so/v0`) in the docs test account (`SENSIBLE_TEST_API_KEY`), on `assets/pdfs/portfolio_insurance_quotes.pdf`: an Anyco auto insurance quote (page 1) and a general liability quote from another insurer (pages 2-3).

All are record-only. No code-test kind can run them yet: the runner segments only with fingerprints, a fixture doc type holds one config, it can't set a doc type's description, and it fails any extraction whose `errors` array isn't empty.

- `files/*.json` (no prefix): the configs. `anyco.json` and `any_insurer.json` are the experiment doc types' configs; `any_insurer_unmatched_fingerprint.json` adds a fingerprint that never matches; `fingerprint_example_anyco.json` is the Fingerprint example's `anyco` config (the `fixture_fallback_auto_insurance_quotes` fixture), used for the `fingerprint_example_llm_*` runs on `exp_fpx_quotes_*` doc types.
- `files/<run>.request.json`: each run's request body, with the Fingerprint Mode, description, and configs of every experiment doc type it named.
- `files/response_<run>.json`: the documents (with the configs that ran, from `classificationSummary`), errors, and parsed output from `GET /documents/<id>`.
- `scripts/run_llm_fingerprint_mode_tests.py`: creates or updates the `exp_llm_fpm_*` doc types and makes the runs (`python3 -I run_llm_fingerprint_mode_tests.py <this folder>`).
- `claims/`: the claims split from the docs change, and Jev's scores.

Frances delegated approval for this run ("make your own decisions"), so each record's `approval.by` names Claude; she reviews them on the PR.

On 2026-12-07 the separate Fingerprint mode example was removed in favor of an addendum to the existing Fingerprint example (`fingerprint_example_llm_*`), the LLM-segmentation claims moved to `fingerprint-mode.md`, and `fingerprint_segmentation_ignores_mode` was narrowed after the fallback-type runs contradicted it (see its `page_change`).
