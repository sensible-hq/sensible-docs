# Checklist: pipeline for sensible#3521

Claude Code session name: portfolio_batch_ocr
Claude Code session ID: 5b5e179a-367e-4a86-ac58-379d17b2bfd5
Engine PR: sensible-hq/sensible#3521
Docs branch: fe_portfolio_batch_docs
Docs PR: sensible-docs#858

Tick an item only when its skill has run and Frances has replied to the report. Under each step, record what it produced. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

- [x] **1. Research the PR** (`update-docs-from-pr` steps 1–2)
  - Merged into the engine's default branch, or still in an open PR: merged into `main` on 2026-11-13, stacked on sensible#3520 (merged)
  - Affected pages: `docs/api/batch-api.md` (hidden), create-batch parameter table only. Not in any OpenAPI spec.
  - Existing docs PR, if any: none; tracking issue sensible-docs#833
  - Extractor directories: none (PR changes only `src/api/extract/`)
  - Frances's reply: Q1 b, don't document `ocrEngine` or `ocrEveryPage` (engineering confirmed: https://github.com/sensible-hq/sensible/pull/3521#issuecomment-7295410686); fix the table's existing errors; Q2 b, create an example.
- [x] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Adapted: no extractor directory, and uploading configs would overwrite the production configs of Frances's existing `bank_statements`, `pay_stubs`, and `1040s` doc types. Ran a real portfolio batch against them instead, with `SENSIBLE_API_KEY`.
  - Sensible app URLs: extraction `cce2533d-dcde-42d6-b71d-18a411aed35a` in batch `fbdab6c5-7e17-480a-b2c2-52c207f27df2`, in the app's Extractions list
  - Config Frances settled on: the portfolio batch request body as run, recorded in `drafts/3521-example.md`; rerun script `.claude/sessions/pipeline-3521/batch-example.sh`
- [x] **3. Comment the example config** (`json5-commenter`)
  - Draft: `drafts/3521-example.md`
  - Comments added: none. The request body is batch API JSON rather than SenseML, and `json5-comments-reference.md` has no entries for its parameters.
  - Frances approved the comments: yes, no comments (the parameter table explains each field)
- [x] **4. Write the example page** (`create-docs-example`)
  - Page: `docs/api/batch-api.md`, new `# Examples` section with a portfolio batch request, the example document, and the actual extraction output. Reuses the published `portfolio_bank_paystub_tax.pdf`, so no new PDF, screenshot, or PII check.
  - Docs PR opened: https://github.com/sensible-hq/sensible-docs/pull/858
- [x] **5. Draft the docs** (`update-docs-from-pr` from step 3)
  - Pages changed: `docs/api/batch-api.md`: `docType` and `portfolioDocTypes` merged into one required either/or row; `segmentDocumentsWith` value cell fixed and now says it requires Portfolio Doc Types (Frances dropped the 400 sentence, because the error message explains itself); step 1 curl trailing comma removed; overview step 2 says `GET` for upload URLs.
  - Vale and Jev judge results: no new alerts. Vale's `Vale.Spelling` on the `docType` key cell matches the sibling key cells, which the table convention leaves unbackticked. Jev's line 19 `unsure` is on unchanged text; its line 154 advisory and Vale's `1040s` are the false positives from step 4.
- [x] **6. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked: the either/or doc type rule, Segment Documents With requiring Portfolio Doc Types, and the example's output; all record only (Q4 a, Q5 a)
  - Records: `scripts/doc-detective/testable-claims/pr-858-portfolio-batch/`
- [ ] **7. Add tests** (`add-doc-tests`)
  - Tests added, or why not: none; all three claims are record only (Q4 a), so there is no page markup. Frances ran TRANSCRIPT.md herself on 2026-11-30.
  - Skipped: record-only claims need no test markup
- [ ] **8. Hand off for merge**
  - Frances merged the docs PR:
  - `close-docs-pr` ran:
