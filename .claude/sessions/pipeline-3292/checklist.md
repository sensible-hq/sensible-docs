# Checklist: pipeline for sensible#3292

Claude Code session name: 20error
Claude Code session ID: cc6adc74-d60a-4eb9-9641-7136eae4f06a
Engine PR: sensible-hq/sensible#3292
Docs branch: error-cap-docs
Docs PR: sensible-docs#860

Tick an item only when its skill has run and Frances has replied to the report. Under each step, record what it produced. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

- [x] **1. Research the PR** (`update-docs-from-pr` steps 1–2)
  - Merged into the engine's default branch, or still in an open PR: merged into `main` on 2026-04-06
  - Affected pages: `reference/openapi_extraction.json` (`ExtractionError` and `Errors` schemas); possibly `docs/Senseml reference/concepts/jsonlogic.md` (log results in `errors`)
  - Existing docs PR, if any: none
  - Extractor directories: `extractors/sensible/errors/` (`all.json`, `goldens/empty_sections.pdf`)
- [x] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Sensible app URLs: https://app.sensible.so/editor/?d=errors&c=all&g=empty_sections (PR's config, unchanged), https://app.sensible.so/editor/?d=errors&c=log&g=empty_sections (adapted: JsonLogic log config, `drafts/3292-log-config.json`)
  - Config Frances settled on: `log` in the `errors` document type, as published (`drafts/3292-log-config.json`)
  - Note: the API removes log entries after the 20-entry cap is applied, so logs can push real errors out of API responses. Frances raised this with eng and treats it as a corner case; the docs say the API omits logs.
- [x] **3. Comment the example config** (`json5-commenter`)
  - Draft: `drafts/3292-example.md` (claims config on `sections.pdf`, `claims` in the `errors` document type; replaces the earlier `log` demo, which stays as test evidence)
  - Frances approved the comments: yes, the claims example
- [x] **4. Write the example page** (`create-docs-example`)
  - Page: `docs/document extraction/best-practices/troubleshoot.md`, new section "Troubleshoot extraction errors" with the claims example (reuses `assets/pdfs/sections.pdf` and `copy_to_section.png`, already published, so no PII review needed)
  - Docs PR opened: https://github.com/sensible-hq/sensible-docs/pull/860
- [x] **5. Draft the docs** (`update-docs-from-pr` from step 3)
  - Pages changed: `reference/openapi_extraction.json` (`Errors`, `ExtractionError`), `docs/Senseml reference/concepts/jsonlogic.md` (log section), `docs/Senseml reference/sections/sections-example-copy-to-section.md` (log output), plus the step 4 example in `troubleshoot.md`
  - Vale and Jev judge results: Vale has no errors or warnings on changed lines. Judge: one advisory on the troubleshoot.md example-document download table (kept, it's the standard example layout); an unsure at jsonlogic.md:844 and a review at copy-to-section:16 are on unchanged lines
- [x] **6. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked: 20 claims scored (11 test, 8 unsure, 1 skip). Ran grouping, 20-entry cap, and invalid-PDF tests with controls on the docs test account; all hold. Not recorded: their claims live only in the API reference, which Frances judged enough. Errors-tab cap: Frances verified it herself in the editor, no test.
  - Records: `scripts/doc-detective/testable-claims/pr-860-error-grouping/` (has `copy_to_section_log_output`)
- [ ] **7. Add tests** (`add-doc-tests`)
  - Tests added, or why not: none
  - Skipped: no claims picked for runnable tests; the one page claim with a record (`copy_to_section_log_output`) is record only
- [ ] **8. Hand off for merge**
  - Frances merged the docs PR: not yet; handed off 2026-12-01
  - `close-docs-pr` ran: not yet; runs after the merge
