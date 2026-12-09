# Checklist: pipeline for sensible#3609

Claude Code session name: type definition
Claude Code session ID: 6bc7396e-6095-452e-ba3b-be167be4d284
Engine PR: sensible-hq/sensible#3609
Docs branch: type-variables
Docs PR: sensible-docs#879

Tick an item only when its skill has run and Frances has replied to the report. Under each step, record what it produced. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

- [x] **1. Research the PR** (`update-docs-from-pr` steps 1–2)
  - Merged into the engine's default branch, or still in an open PR: merged into `main` on 2026-12-04
  - Affected pages: new concept page for type variables beside `concepts/anchor-nuances.md` (Anchor variables); pointer from `field-query-object/types.md`; `concepts/index.md`
  - Existing docs PR, if any: none
  - Extractor directories: `extractors/sensible/named_types`, `extractors/sensible/named_types_scope`
- [x] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Sensible app URLs: https://app.sensible.so/editor/?d=named_types&c=all&g=number_separators, https://app.sensible.so/editor/?d=named_types_scope&c=all&g=number_separators, https://app.sensible.so/editor/?d=named_types&c=docs_example&g=number_separators
  - Config Frances settled on: Frances unattended this run, so Claude chose `named_types/docs_example`: two type definitions (`commaDecimal`, `euAmount` built from it) reused across three `row` fields on `number_separators.pdf`; extraction checked against production
- [x] **3. Comment the example config** (`json5-commenter`)
  - Draft: `drafts/3609-example.md`
  - Frances approved the comments: Frances unattended; Claude used the reference's canonical comments for `id`, `anchor`, `start`, `match`, `type`, and `row`, and wrote its own comments for the type definitions and refs, which the reference doesn't cover
- [x] **4. Write the example page** (`create-docs-example`)
  - Page: `docs/Senseml reference/concepts/anchor-nuances.md`, retitled Variables, covering anchor and type variables (Frances asked for one page on 2026-12-09; it was first a separate `type-variables.md`), example document `assets/pdfs/type_variables.pdf`
  - Docs PR opened: https://github.com/sensible-hq/sensible-docs/pull/879
- [x] **5. Draft the docs** (`update-docs-from-pr` from step 3)
  - Pages changed: `concepts/type-variables.md` (where refs go, scope, troubleshooting), `field-query-object/types.md` (pointer to Type variables)
  - Vale and Jev judge results: Vale 0 errors and 0 warnings on changed lines; Jev 3 violations, all on unchanged lines of `types.md` (171, 278, 512), and 1 advisory unsure on the scope heading, kept because the section holds 5 rules
- [x] **6. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked: Frances unattended; Claude tested 9 of 28 claims (25 scored test, 3 unsure): the example output, ref with extra keys, refs in table columns and nested definitions, definition order, forward references, conditional branches, sections scope, undefined ref, cycles. All hold
  - Records: `scripts/doc-detective/testable-claims/pr-879-type-variables/` (12 record-only claims, 4 of them for anchor variables; approval marked as not yet reviewed by Frances)
- [x] **7. Add tests** (`add-doc-tests`)
  - Tests added, or why not: `extract_type_variables` code test at priority 2, seen to fail with OUTPUT_DRIFT, passes; report `scripts/doc-detective/reports/docs-senseml-reference-concepts-anchor-nuances.html`, run with the document link pointed at the branch because the PDF isn't on v0 until merge
- [ ] **8. Hand off for merge**
  - Frances merged the docs PR:
  - `close-docs-pr` ran:
- [ ] **9. Report the effort** (`effort-report`, after post-merge edits)
  - Claim coverage:
  - Frances's check:
