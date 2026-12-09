# Checklist: pipeline for sensible#3609

Claude Code session name: type definition
Claude Code session ID: 6bc7396e-6095-452e-ba3b-be167be4d284
Engine PR: sensible-hq/sensible#3609
Docs branch: <branch, once step 4 creates it>
Docs PR: <sensible-docs#number, once step 4 opens it>

Tick an item only when its skill has run and Frances has replied to the report. Under each step, record what it produced. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

- [ ] **1. Research the PR** (`update-docs-from-pr` steps 1–2)
  - Merged into the engine's default branch, or still in an open PR: merged into `main` on 2026-12-04
  - Affected pages: new concept page for type variables beside `concepts/anchor-nuances.md` (Anchor variables); pointer from `field-query-object/types.md`; `concepts/index.md`
  - Existing docs PR, if any: none
  - Extractor directories: `extractors/sensible/named_types`, `extractors/sensible/named_types_scope`
- [ ] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Sensible app URLs: https://app.sensible.so/editor/?d=named_types&c=all&g=number_separators, https://app.sensible.so/editor/?d=named_types_scope&c=all&g=number_separators, https://app.sensible.so/editor/?d=named_types&c=docs_example&g=number_separators
  - Config Frances settled on: Frances unattended this run, so Claude chose `named_types/docs_example`: two type definitions (`commaDecimal`, `euAmount` built from it) reused across three `row` fields on `number_separators.pdf`; extraction checked against production
- [ ] **3. Comment the example config** (`json5-commenter`)
  - Draft: `drafts/3609-example.md`
  - Frances approved the comments: Frances unattended; Claude used the reference's canonical comments for `id`, `anchor`, `start`, `match`, `type`, and `row`, and wrote its own comments for the type definitions and refs, which the reference doesn't cover
- [ ] **4. Write the example page** (`create-docs-example`)
  - Page:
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
