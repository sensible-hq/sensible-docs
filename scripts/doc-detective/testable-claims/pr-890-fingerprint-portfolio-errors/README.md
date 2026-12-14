# Evidence from the 2026-12-14 fingerprint portfolio error claim tests

The evidence records in this folder (`*.json`; shape: `scripts/doc-detective/schemas/evidence.schema.json`) are the claims from `extract-testable-claims` on sensible-hq/sensible-docs#890, which documents sensible-hq/sensible#3524. The claims are in the `segment_documents_with` request description in `reference/openapi_extraction.json`. API reference pages are generated and can't carry a tested-claims comment, so the records point to the Portfolio parameters table in `portfolio.md`, which documents the same parameter.

Every run was an `extract_from_url` portfolio extraction, segmented with fingerprints, on production (`https://api.sensible.so/v0`) in the docs test account (`SENSIBLE_TEST_API_KEY`), on `assets/pdfs/portfolio_fallback.pdf`: an invoice, a car insurance quote, a bank statement, and a loss run. The `fixture_fallback_*` doc types (`scripts/doc-detective/fixtures/portfolio_fallback/`) match pages 2 and 4.

All are record-only. The code-test runner fails any extraction whose `errors` array isn't empty or whose status is `FAILED`, and its fixture doc types hold one config each, so it can't run these.

- `files/*.json` (no prefix): the configs. `any_insurer.json` has no fingerprint; `any_insurer_unmatched_fingerprint.json` has a fingerprint that never matches.
- `files/<run>.request.json`: each run's request body, with the configs of every experiment doc type it named.
- `files/response_<run>.json`: status, `error`, `errors`, and the documents from `GET /documents/<id>`.
- `scripts/run_fingerprint_errors_tests.py`: creates or updates the `exp_fperr_*` doc types and makes the runs (`python3 -I run_fingerprint_errors_tests.py <this folder>`).
- `claims/`: the claims split from the docs change, and Jev's scores.

Frances delegated approval for this session ("make your own decisions"), so each record's `approval.by` names Claude; she reviews them on the PR.
