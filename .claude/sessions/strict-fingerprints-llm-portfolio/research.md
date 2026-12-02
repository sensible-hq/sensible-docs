# Research: Fingerprint Mode in LLM-segmented portfolios (sensible#3215)

Preliminary findings from the `fallback_fingerprints` session (2026-12-02), written for the pipeline session that documents sensible-hq/sensible#3215. Customer names are internal, so this page calls the customer "Customer B". The Slack and Notion links name them.

## Source PRs

| PR | State | What it does |
| --- | --- | --- |
| [sensible#3215](https://github.com/sensible-hq/sensible/pull/3215) | merged 2026-01-20, still `doc_changes_needed` | In LLM-segmented portfolios, a segment whose document type is in strict Fingerprint Mode and matches no config's fingerprint is dropped and reported in the portfolio's `errors`, with its page range, instead of being silently skipped. This PR created the portfolio `errors` array. |
| [sensible#2812](https://github.com/sensible-hq/sensible/pull/2812) | merged 2025-02-13 | Context: makes LLM-segmented portfolios check fingerprints before choosing a config within each segment's document type, "mirror[ing] how we check for fingerprints just before running `extractConfiguration` in standalone extractions." Fixed a product-feedback bug. |
| [sensible#3523](https://github.com/sensible-hq/sensible/pull/3523), [sensible#3524](https://github.com/sensible-hq/sensible/pull/3524) | merged, documented in sensible-docs#857 and #867 | Fallback document type, and fingerprint-less config errors. #3524 extended the same `errors` array. A fallback type in strict mode runs no configs. |

No sensible-docs PR or issue mentions #3215 (searched 2026-12-02).

## How it works (engine `main`)

LLM segmentation works in two steps (Horacio, #d-saaf, 2025-07-25):

1. The LLM decides each segment's pages and document type, from the document types' descriptions.
2. For each segment, Sensible picks configs within that document type using fingerprints, as in a standalone extraction (`src/engine/llm-classifier.ts`, `getLLMPortfolioDocumentRange`, which calls `filterConfigurationsOnFingerprints` with the document type's schema).

In step 2, the document type's Fingerprint Mode applies:

- **Normal:** as in the standalone table in `fingerprint-mode.md`: run the passing fingerprinted configs; if every fingerprinted config fails, run the configs without fingerprints (or all configs, if all are fingerprinted).
- **Strict:** if no config's fingerprint passes, `NoMatchingFingerprintException` (`src/engine/fingerprints.ts:125`). The segment is dropped and added to `errors` as `{documentType, startPage, endPage, error: "No fingerprints match for this PDF and fingerprint_mode is set to strict"}` (message: `fingerprints.ts:17`). Per the standalone table, strict mode also fails when the document type has no fingerprinted configs at all. Untested in a portfolio.

Fingerprint segmentation itself still ignores Fingerprint Mode, as far as known.

## Problems in the current docs

1. **`docs/Senseml reference/document-type-settings/fingerprint-mode.md`, "Portfolio files" section:** "Sensible ignores the document type's Fingerprint Mode setting for portfolio files." Wrong for LLM-segmented portfolios (step 2 above), and for a fallback document type (sensible#3523). Its excerpt also says "for standalone files".
2. **`reference/openapi_extraction.json`, `PortfolioError`:** the description and example cover only #3524's fingerprint-less errors, which have no page range. #3215's strict-mode rejections use the same schema, with `startPage` and `endPage`.
3. **`docs/document extraction/portfolio.md`:** doesn't say that in LLM mode fingerprints still choose the config within each segment's document type. Readers assume "LLM mode" means fingerprints don't matter.

## Customer scenario (Customer B)

Customer B extracts very large mixed portfolios (one was 397+ pages) using LLM segmentation. Their document types are hybrids. For example, `appraisal_report` has a layout config for Form 1004, with a fingerprint, plus LLM configs, without fingerprints, for appraisals in other formats.

- They need LLM segmentation because the LLM configs have no fingerprints, and fingerprint segmentation can't match a config without one.
- They need fingerprints in step 2 so Form 1004 pages go to the layout config, and other appraisals don't.
- Failure that started it: pages 43–44 went to `form_1004` on coverage score although its fingerprint didn't match. They asked that a config whose fingerprint doesn't match "be excluded from consideration, regardless of coverage score."
- Customer success advised strict Fingerprint Mode. That dropped whole segments with null output and no explanation, which led to sensible#3215.

**Open point:** what Customer B asked for (skip the mismatched fingerprinted config, run the others) is what **normal** mode is documented to do after #2812. Strict mode drops the segment instead. Normal mode's behavior in LLM-segmented portfolios is untested, and it's the likely recommendation for this pattern.

Sources:

- [Notion: Fingerprints not taken into account after docs are split by LLM portfolio](https://app.notion.com/p/192c7dd497888028a5a5d8f76b5d1f64) (2025-02, led to sensible#2812)
- [Notion: Enable Fingerprinting Support in LLM-Based Portfolio Splitting for Hybrid Document Types](https://app.notion.com/p/22cc7dd4978880749474e2dedd190a6c) (2025-07)
- [Notion: Better error messaging for LLM Portfolio extraction with strict fingerprinting](https://app.notion.com/p/24cc7dd497888035b631f6178cc6e42d) (2025-08, led to sensible#3215)
- [Slack #d-saaf, 2025-07-25: Horacio on the two steps and strict mode](https://sensiblehq.slack.com/archives/C08HN0DQ58F/p1753471206517219)
- [Slack #d-saaf, 2025-07-14: advising strict mode](https://sensiblehq.slack.com/archives/C08HN0DQ58F/p1752515053057169)
- Slack #customer-success, 2025-02-19 (Devon): a bug in the first #2812 release used a matching config for non-matching documents in the same portfolio; fixed after.

## Claims to test (step 6)

On the docs test account, with LLM segmentation. The `llm_auto_insurance_quotes` and `llm_loss_run_reports` doc types already exist there, with descriptions and fingerprinted `portfolio` configs.

1. Normal mode, a segment whose fingerprinted configs all fail: Sensible runs the document type's configs without fingerprints. Control: the matching document runs the fingerprinted config.
2. Strict mode, the same segment: dropped, with an `errors` entry carrying the page range and the strict-mode message. Control: normal mode extracts it.
3. Strict mode, a document type with no fingerprinted configs: is the segment dropped? The standalone table says 400; unknown in a portfolio.
4. Fingerprint segmentation ignores Fingerprint Mode (the part of `fingerprint-mode.md` that may still hold).

## Proposed doc changes

- `fingerprint-mode.md`: replace "Portfolio files" with what applies in each segmentation mode, and fix the excerpt.
- `portfolio.md`: in LLM mode, the LLM segments and classifies, then fingerprints choose configs within each document type. Present the hybrid pattern (layout config with a fingerprint plus an LLM config without one) with normal mode. Describe strict mode as dropping unmatched segments and reporting them in `errors`.
- `PortfolioError` in the spec: cover strict-mode rejections, with a page range.
- Check whether `fingerprint.md` and the Fallbacks topic need a pointer.
