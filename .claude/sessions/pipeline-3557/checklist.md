# Checklist: pipeline for sensible#3557

Claude Code session name: pipeline-3557
Claude Code session ID: 8010802d-af68-4fa6-af5a-bc60da14fb82
Engine PR: sensible-hq/sensible#3557
Docs branch: fe_nested_page_range_docs
Docs PR: <sensible-docs#number, once step 4 opens it>

Tick an item only when its skill has run and Frances has replied to the report. Under each step, record what it produced. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

Run mode: Frances started this run unattended ("I won't be monitoring so make your own decisions"), so each step is ticked on Claude's own review rather than her reply. She reviews everything at the docs PR.

- [x] **1. Research the PR** (`update-docs-from-pr` steps 1–2)
  - Merged into the engine's default branch, or still in an open PR: merged into `main` on 2026-11-20. Split out of sensible#3527 (closed, not merged). No schema change; the generated schema diff is hash churn only.
  - Affected pages: `docs/Senseml reference/preprocessors/page-range.md` (nested ranges count from the window, clamp to its end, invalid ranges ignored with a `configuration` error, `endPage` 0 means no end); the `pageRange` rows of `list.md`, `query-group.md`, `nlp-table.md` (counted from the config-level range, section, or portfolio subdocument); `startsOnPage` in `remove-header.md` and `remove-footer.md` (counts from the first page of a config-level range).
  - Existing docs PR, if any: none
  - Extractor directories: none (PR changes only `src/`)
- [x] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Adapted: no extractor directory. Built a config on the published `assets/pdfs/portfolio_bank_paystub_tax.pdf` (pages 0–1 tax return, 2–6 bank statement, 7 paystub) and uploaded it with `SENSIBLE_API_KEY` as new doc type `nested_page_range`.
  - Sensible app URLs: https://app.sensible.so/editor/?d=nested_page_range&c=nested_page_range&g=portfolio_bank_paystub_tax
  - Config Frances settled on: Claude's choice (unattended run): `drafts/3557/nested_page_range.json`. A config-level range keeps the statement (pages 2–6); one queryGroup reads the statement's first page with `startPage: 0, endPage: 1`, another its last page with `startPage: 4`, which counts from the statement's start and stops at its end. Sync extraction returned all 4 values with no errors. Dropped a first draft's `list` field, which returned dozens of rows.
- [x] **3. Comment the example config** (`json5-commenter`)
  - Draft: `drafts/3557-example.md`
  - Comments added: the JSON5 header, `id` (on `account_holder`), and `type: currency`, the only keys in the config with canonical entries. No entries exist for `pageRange`, `startPage`, `endPage`, `queryGroup`, `queries`, or `description`.
  - Frances approved the comments: not asked (unattended run); kept the canonical comments only
- [ ] **4. Write the example page** (`create-docs-example`)
  - Page: `docs/Senseml reference/preprocessors/page-range.md`, new `# Examples` section (the page had none): a config-level range keeps a bank statement inside a tax return + statement + paystub file, and two Query Group fields count their own ranges from the statement's start. Reuses the published `portfolio_bank_paystub_tax.pdf` with a download table and no screenshot, as `batch-api.md` does, so no new PDF or PII check. The PDF's names were already published.
  - Docs PR opened:
- [ ] **5. Draft the docs** (`update-docs-from-pr` from step 3)
  - Pages changed:
  - Vale and Jev judge results:
- [ ] **6. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked:
  - Records: `scripts/doc-detective/testable-claims/pr-<docs-pr>-<feature>/`
- [ ] **7. Add tests** (`add-doc-tests`)
  - Tests added, or why not:
- [ ] **8. Hand off for merge**
  - Frances merged the docs PR:
  - `close-docs-pr` ran:
- [ ] **9. Report the effort** (`effort-report`, after post-merge edits)
  - Claim coverage:
  - Frances's check:
