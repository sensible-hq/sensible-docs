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
  - Frances's reply: don't document `ocrEngine` or `ocrEveryPage` (engineering confirmed: https://github.com/sensible-hq/sensible/pull/3521#issuecomment-7295410686); fix the table's existing errors; create an example.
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
  - Claims Frances picked: the either/or doc type rule, Segment Documents With requiring Portfolio Doc Types, and the example's output; all record only; the example's evidence is the run in Frances's account rather than a rerun in the docs test account
  - Records: `scripts/doc-detective/testable-claims/pr-858-portfolio-batch/`
- [ ] **7. Add tests** (`add-doc-tests`)
  - Tests added, or why not: none; all three claims are record only, so there is no page markup. Frances ran TRANSCRIPT.md herself on 2026-11-30.
  - Skipped: record-only claims need no test markup
- [ ] **8. Hand off for merge**
  - Frances merged the docs PR:
  - `close-docs-pr` ran:

## Where the run stands (2026-11-30, end of day)

Resume from step 8. Everything through step 6 is committed and pushed to `fe_portfolio_batch_docs`, and docs PR #858 is open with no CI checks on the branch.

Decisions made in this run:

- `ocrEngine` and `ocrEveryPage` stay undocumented, matching the other portfolio endpoints. Engineering confirmed it on the source PR: https://github.com/sensible-hq/sensible/pull/3521#issuecomment-7295410686
- The page gets a portfolio batch example built from a real run, with no inline comments, because the parameter table explains each field.
- `docType` and `portfolioDocTypes` share one row marked required, using the `match<br/>or<br/>range` pattern from the Split Lines and Linearize pages.
- The Segment Documents With row states that it requires Portfolio Doc Types but doesn't describe the 400, because the error message names the missing parameter.
- The three tested claims are record only, with evidence in `scripts/doc-detective/testable-claims/pr-858-portfolio-batch/`. `TRANSCRIPT.md` there has every call as a runnable curl command with its saved response; Frances ran it and it worked.
- The misleading error for sending both `docType` and `portfolioDocTypes` goes to engineering as a comment on sensible-hq/sensible#3521, not as an issue.

Waiting on Frances:

- Post the drafted comment (`engine-comment.md` in this folder) on sensible-hq/sensible#3521 suggesting "Specify docType or portfolioDocTypes, not both". Then update `bug` in `batch_doc_type_either_or` (in `build_records.py`) to `status: reported` with the comment's link, rerun `build_records.py`, `codetests/evidence.py check`, and `test_matrix.py`, and push.
- Review and squash-merge #858. Then run `close-docs-pr` on #858: it closes sensible-docs#833 and swaps `doc_changes_needed` for `docs_done` on sensible-hq/sensible#3521.

Loose ends outside the branch: `drafts/3521-example.md` sits uncommitted in the main checkout, and the worktree path is in the main checkout's uncommitted `.claude/settings.json` `additionalDirectories`, which `close-docs-pr` removes.
