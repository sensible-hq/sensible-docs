# Checklist: pipeline for sensible#3535

Claude Code session name: delete-api
Claude Code session ID: 59d60daa-3a40-4c4b-8c48-6bc3edbe23d2
Engine PR: sensible-hq/sensible#3535
Docs branch: delete-extractions
Docs PR: sensible-docs#880

Tick an item only when its skill has run and Frances has replied to the report. Under each step, record what it produced. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

Frances asked for an unattended run ("make your own decisions, i won't be monitoring"), so Claude ticks each step on its own judgment instead of waiting for her reply.

- [x] **1. Research the PR** (`update-docs-from-pr` steps 1–2)
  - Merged into the engine's default branch, or still in an open PR: merged into `main` 2026-11-20. Related fix sensible#3537 (sync extractions start as PROCESSING) also merged.
  - Affected pages: `reference/openapi_extraction.json` (new `DELETE /extractions/{id}` operation, new `deleted` field on the retrieval responses); new reference stub `reference/Extraction/retrieve-extractions/delete-extraction.md`. No `docs/` page mentions deleting extractions.
  - Existing docs PR, if any: none
  - Extractor directories: none. The PR adds an API endpoint, gated per account by the `extraction-deletion` feature. Both the test account and Frances's account return 403 "Feature not activated".
- [ ] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Skipped: sensible#3535 adds an API endpoint and has no extractor directory or SenseML config to upload.
  - Sensible app URLs: none
  - Config Frances settled on: none
- [ ] **3. Comment the example config** (`json5-commenter`)
  - Skipped: no SenseML config to comment.
  - Draft: none
  - Frances approved the comments: none
- [ ] **4. Write the example page** (`create-docs-example`)
  - Skipped: `create-docs-example` builds a section from an extractor and a golden PDF, and this PR has neither. The endpoint's example request lives in the OpenAPI spec, so step 5 creates the branch, worktree, and docs PR.
  - Page: none
  - Docs PR opened: sensible-docs#880, opened in step 5
- [x] **5. Draft the docs** (`update-docs-from-pr` from step 3)
  - Pages changed: `reference/openapi_extraction.json` only. New `DELETE /extractions/{id}` operation (`delete-extraction`, under the Retrieve extractions tag); new `ExtractionDeleted` schema wired into the list and retrieval responses; a sentence on deleted extractions in the Retrieve extraction by ID description; shared 403, 404, and 409 responses. ReadMe's spec sync creates the reference stub page, so no `reference/**/*.md` edit.
  - Vale and Jev judge results: Vale doesn't lint JSON, so the new description prose was linted as a scratch `.md` copy: 0 errors, 0 warnings, 0 suggestions. Jev judge on the same prose: 1 candidate, ok.
- [x] **6. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked: none yet. Claude picked the 10 claims Jev scored `test` (deletion status codes 204, 400, 409; the `deleted` field; retrieve, Excel, and CSV behavior after deletion; combined spreadsheets) for a live run once deletion is on for the test account. Evidence for all 16 claims is engine code and `src/api/extractions/delete.int.ts` in sensible#3535. One claim has a live run: the test account gets 403 `Feature not activated`.
  - Records: `scripts/doc-detective/testable-claims/pr-880-delete-extraction/claims/` (claims list and Jev scores only; no approved records)
- [ ] **7. Add tests** (`add-doc-tests`)
  - Skipped: the `extraction-deletion` feature is off for the docs test account, so every deletion test would get 403. Turning it on takes `scripts/accounts.ts extraction-deletion <account> --enable` in the engine repo against production, which is Sensible engineering's call.
  - Tests added, or why not: none; see the Skipped line
- [ ] **8. Hand off for merge**
  - Frances merged the docs PR:
  - `close-docs-pr` ran:
- [ ] **9. Report the effort** (`effort-report`, after post-merge edits)
  - Claim coverage:
  - Frances's check:
