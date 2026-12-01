# Checklist: pipeline for sensible#3523

Claude Code session name: portfolio-fallback-type, fallback_fingerprints
Claude Code session ID: 4c584569-7428-43c7-8dcd-fd9a44804fa9, 9726de4a-cd0c-4a7b-8c59-b42c95c0d673
Engine PR: sensible-hq/sensible#3523
Docs branch: portfolio-fallback-type
Docs PR: sensible-docs#857

The run covers sensible-hq/sensible#3524 too, as a related PR. Both PRs fix the same problem (portfolio pages that no fingerprint matches), and one docs PR covers both.

Tick an item only when its skill has run and Frances has replied to the report. Under each step, record what it produced. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

- [x] **1. Research the PR** (`update-docs-from-pr` steps 1–2)
  - Merged into the engine's default branch, or still in an open PR: both merged into `main` on Nov 16, 2026 (#3523 at 17:30 UTC, #3524 at 20:21 UTC). The app UI for #3524, sensible-hq/sensible-app#1907, is still open.
  - Affected pages: `docs/document extraction/portfolio.md`, `docs/api/batch-api.md`, `reference/openapi_extraction.json` (portfolio request schemas, `ExtractionPortfolioRetrievalResponse`), `docs/Senseml reference/config-settings/fingerprint.md` (portfolios section), and the draft example page on this branch.
  - Existing docs PR, if any: none. Branch `portfolio-fallback-type` is pushed with research notes and a draft example page, and no PR.
  - Extractor directories: `extractors/11multidoc/multi_fallback` and `extractors/llm_portfolio/multi_class_tax_forms_blank_page_fallback` (#3523); `extractors/11multidoc/big_page` changed in #3524.
  - Earlier session: `research-feature` skill added and run, research notes in `research.md` with the customer anonymized.
- [x] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Sensible app URLs: `multi_fallback` uploaded to the personal dev account in the earlier session, for example https://app.sensible.so/editor/?d=unmatched_pages&c=all&g=multi_fallback_goldens_fallback
  - Config Frances settled on: the commented config on `docs/document extraction/portfolio-fallback-example.md` (doc types `auto_insurance_quotes`, `loss_run_reports`, and `other_documents` with the `catch_all` LLM config)
  - Earlier session: the PR golden has PII, so the example uses public docs assets instead (`assets/pdfs/portfolio_fallback.pdf`), verified on the personal dev account.
- [x] **3. Comment the example config** (`json5-commenter`)
  - Draft: `drafts/3523-example.md`
  - Frances approved the comments: yes, Nov 30, 2026 (header, `id`, and `type` canonical comments added to her two existing ones)
- [x] **4. Write the example page** (`create-docs-example`)
  - Page: `docs/document extraction/portfolio.md#fallback-example` (drafted as a standalone page in the earlier session, moved into `portfolio.md` in step 5 at Frances's request)
  - Docs PR opened: https://github.com/sensible-hq/sensible-docs/pull/857
- [x] **5. Draft the docs** (`update-docs-from-pr` from step 3)
  - Pages changed: `reference/openapi_extraction.json` (`fallback_type` on both portfolio request schemas, portfolio `errors` on the GET response), `docs/document extraction/portfolio.md`, `docs/Senseml reference/config-settings/fingerprint.md`, `docs/api/batch-api.md`; example page renamed to `portfolio-fallback-example.md` because the style hook blocks `doc:draft-*` links
  - Vale and Jev judge results: Vale clean on changed lines except `fallbackType` in the batch key column, left unformatted like its sibling rows. Jev: 1 advisory violation on the standard example document download table (false positive), 1 unsure on an unchanged batch-api line
- [x] **6. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked: the 5 code-only claims (consecutive unmatched run, blank run skipped, LLM unknown to fallback, config errors without page range, generate_upload_url accepts fallback_type) plus the Fallback example output re-run. All ran on the docs test account; all hold.
  - Records: `scripts/doc-detective/testable-claims/pr-857-portfolio-fallback/` (5 record-only claims, approved 2026-11-30; the Fallback example output goes to step 7 at priority 2)
- [x] **7. Add tests** (`add-doc-tests`)
  - Tests added, or why not: `extract_fallback_example_output` in portfolio.md's Fallback example (priority 2, 1 extraction a month). It runs the page's own `catch_all` block beside two fixtures (`fixtures/portfolio_fallback/`) with `fallback_type`, which needed a runner extension (fixtures and samples in one test, plus the `fallback_type` option). Seen to fail: `SEGMENTS_DRIFT` with a wrong page range, and `EXTRACTION_ERROR` without `fallback_type`. Passed on a scratch copy pointing at the branch PDF; the saved report on the real page waits on the PDF reaching v0.
- [ ] **8. Hand off for merge**
  - Frances merged the docs PR:
  - `close-docs-pr` ran:
  - After merge, before `close-docs-pr`: rerun the Fallback example test on the real page, once `portfolio_fallback.pdf` is on v0: `bash -ic 'DOC_TESTS_SAVE_REPORT=1 scripts/doc-detective/run.sh "docs/document extraction/portfolio.md"'`. Commit the saved report and `TEST-MATRIX.md` to v0, and attach the report to the PR. Before merge it can only run against the branch PDF (passed on a scratch copy, 2026-12-01).
  - After merge: add a ReadMe redirect from `/docs/fallback-configs` to `/docs/fallbacks`.
