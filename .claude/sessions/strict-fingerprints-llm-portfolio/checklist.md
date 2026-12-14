# Checklist: pipeline for sensible#3215

Claude Code session name: llm-strict-fingerprint
Claude Code session ID: e25e16e2-35af-4ad0-a9a8-ec0a3b5b9991
Engine PR: sensible-hq/sensible#3215
Docs branch: strict-fingerprints-llm-portfolio
Docs PR: sensible-docs#868 (docs and reference only); stacked records PR on branch strict-fingerprints-llm-portfolio-records

Tick an item only when its skill has run and Frances has replied to the report. Under each step, record what it produced. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

Frances's reported effort interacting with AI on this PR: **high**, one of the highest so far (Frances, 2026-12-07).

Related PRs: sensible-hq/sensible#2812 (context). Preliminary research and handoff notes: `research.md` and `handoff.md` in this folder.

- [x] **1. Research the PR** (`update-docs-from-pr` steps 1–2)
  - Merged into the engine's default branch, or still in an open PR: merged into `main` 2026-01-20; label still `doc_changes_needed`
  - Affected pages: `docs/Senseml reference/document-type-settings/fingerprint-mode.md` (Portfolio files section and excerpt are wrong for LLM mode), `docs/document extraction/portfolio.md` (LLM mode and `errors`), `reference/openapi_extraction.json` `PortfolioError`; check `fingerprint.md`
  - Existing docs PR, if any: none (`gh pr list --search "sensible#3215"` returns `[]`)
  - Extractor directories: none added by the PR (golden updates only). Closest existing: `extractors/llm_portfolio/multi_class_tax_forms` (types w2, 1040, 941, 4868; `w2` is strict, golden shows page 9 rejected)
- [x] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Sensible app URLs: https://app.sensible.so/editor/?d=insurance_quotes&c=anyco&g=portfolio_insurance_quotes , https://app.sensible.so/editor/?d=insurance_quotes&c=any_insurer&g=portfolio_insurance_quotes (personal account). Adapted: the PR has no extractor directory, so the example is a new `insurance_quotes` doc type on `assets/pdfs/portfolio_insurance_quotes.pdf` (AnyCo auto quote + Harborview CGL quote)
  - Config Frances settled on: autonomous run (Frances, 2026-12-02: "make your own decisions"); Claude chose `anyco` (layout, fingerprinted) + `any_insurer` (LLM, no fingerprint). Verified on the test account: normal mode runs `any_insurer` on pages 1-2; strict mode drops them with an `errors` entry
- [x] **3. Comment the example config** (`json5-commenter`)
  - Draft: `drafts/3215-example.md`
  - Frances approved the comments: autonomous run; Claude settled them. Canonical comments from the reference, plus custom comments on the fingerprint and the fingerprint-less config explaining their roles in LLM mode
- [x] **4. Write the example page** (`create-docs-example`)
  - Page: no separate example page in the end. Review removed the "Fingerprint mode example" and a later Fingerprint example addendum; the example scenario and the Standard/Strict table live on `fingerprint-mode.md`
  - Docs PR opened: https://github.com/sensible-hq/sensible-docs/pull/868
- [x] **5. Draft the docs** (`update-docs-from-pr` from step 3)
  - Pages changed: `portfolio.md` (new "Fingerprints in LLM mode" section, pointer from the LLM mode step), `fingerprint-mode.md` (excerpt, scope list, Portfolio files section; two pre-existing sentences reworded for the judge), `reference/openapi_extraction.json` (`PortfolioError` and the `errors` array descriptions)
  - Vale and Jev judge results: Vale clean on changed lines. Jev: no violations on changed lines; left two advisory false positives ("segments" as a verb; the house download table) and one unsure at 0.30 on the scoring sentence
- [x] **6. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked: delegated; Claude recorded all 9 (all scored `test`) as record-only, because no code-test kind runs LLM segmentation, multi-config fixtures, or expected `errors` entries
  - Records: `scripts/doc-detective/testable-claims/pr-868-llm-fingerprint-mode/`
- [x] **7. Add tests** (`add-doc-tests`)
  - Tests added, or why not: no new markup; 6 record-only claims remain (5 `llm_*` under "Fingerprint testing" on `fingerprint-mode.md`, plus `fingerprint_segmentation_ignores_mode`). The page's 2 existing code tests on `portfolio.md` pass after the edits
- [ ] **8. Hand off for merge**
  - Frances merged the docs PR: not yet; handed off for review 2026-12-02
  - `close-docs-pr` ran: not yet; runs after Frances merges
