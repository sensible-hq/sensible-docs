# Docs impact of the proposed model

Companion to [proposal.md](proposal.md). It shows which docs topics would change if engineering adopted the proposed model, where each change goes, and mockups of the parameter tables before and after. The proposed names (`when_no_fingerprint_matches`, `catch_all_type`, `leftovers`) are placeholders for engineering to settle.

## Affected topics

| Topic | File | Where | Change |
| --- | --- | --- | --- |
| Fingerprint mode | `docs/Senseml reference/document-type-settings/fingerprint-mode.md` | Whole page: title, excerpt, intro, the "Standalone files" table, "Portfolio files" | Rename to "When no fingerprint matches". Replace the body with the three-sentence mockup in the proposal and the doc type settings table below. The "Extraction scoring" section stays. |
| Document type settings | `docs/Senseml reference/document-type-settings/index.md` | Front matter excerpt and description, line 24 | Rename the link and the setting name. |
| Multi-document extractions | `docs/document extraction/portfolio.md` | "Fallback document type for unidentified document segments in a portfolio" | Rename to "Catch-all document type". Add that it also gets documents skipped because no fingerprint matched, in both segmentation modes. |
| | | "Fingerprints in LLM mode" | Cut to two sentences and a link: in LLM mode, fingerprints choose configs within each document type, as described on the When No Fingerprint Matches page. The per-mode exceptions go away. |
| | | Step 1, the "Fingerprint mode" bullet | Replace the `errors` sentence with `leftovers`. |
| | | "Fingerprint mode example", last paragraph | Strict becomes `skip_document`. The quote appears in `leftovers` with reason `no_fingerprint_match`, or is extracted by the catch-all type if the request names one. |
| | | "Fallback example" | Rename the parameter in the request and prose. The last paragraph's `errors` entry becomes a `leftovers` entry. |
| Fingerprints | `docs/Senseml reference/config-settings/fingerprint.md` | "Fingerprint scoring", standalone paragraph, the link to Fingerprint mode | Rename the link. Syntax sections unchanged (the proposal leaves the syntax problem to its own proposal). |
| Fallbacks | `docs/Senseml reference/concepts/fallbacks.md` | "Extract unknown documents in portfolios with fallback document types" | Rename to the catch-all type, and say it also catches documents no config's fingerprint matched. |
| Batch API | `docs/api/batch-api.md` | line 171 | No change: `segment_documents_with` keeps its name. |
| Create, get, list, update document type (API reference) | `reference/openapi_configuration.json`, `DocumentTypeOutput` (used by `DocumentType`, `PostDocumentType`, `PutDocumentType`) | `fingerprint_mode` property | Replace with `when_no_fingerprint_matches`. The generated pages under `reference/Configuration/document-type/` pick it up. |
| Standalone extraction endpoints (API reference) | `reference/openapi_configuration.json` and `reference/openapi_extraction.json`, the 400 error message examples | "No fingerprints match for this PDF and fingerprint_mode is set to strict" | Remove from the 400 list. Add `leftovers` to the standalone response. |
| Portfolio extraction endpoints (API reference) | `reference/openapi_extraction.json`: `ExtractFromUrlPortfolioRequest`, `GenerateUrlPortfolioRequest`, `PortfolioFallbackType` | `fallback_type` | Replace with `catch_all_type`. |
| Portfolio responses (API reference) | `reference/openapi_extraction.json`: `ExtractionPortfolioRetrievalResponse`, `MultiExtractionSummaryResponse`, `PortfolioFallbackTypeResponse`, `PortfolioError` | `fallback_type`, `errors` | Replace with `catch_all_type` and `leftovers`. |
| Changelog | new entry | | One entry per behavior change: renamed setting, renamed parameter, leftovers replacing errors, standalone no longer returning 400. |

Outside the docs repo: the Sensible app's doc type **Settings** tab labels the setting "Fingerprint mode", and its portfolio extraction dialog would need the catch-all type.

## Mockup: document type settings

This table goes on the renamed When No Fingerprint Matches page, and the same row goes in the API reference's document type schema.

**Today**

| key | value | description |
| :-- | :---- | :---------- |
| fingerprint_mode | `fallback_to_all`, `strict`. default: `fallback_to_all` | The Sensible app defaults to `fallback_to_all`. |

**Proposed**

| key | value | description |
| :-- | :---- | :---------- |
| when_no_fingerprint_matches | `run_configs_without_fingerprints`, `skip_document`. default: `run_configs_without_fingerprints` | What Sensible does with a document when none of the document type's configs have a fingerprint that passes. Applies to standalone extractions and to every document in a portfolio. <br/>For `run_configs_without_fingerprints`, Sensible runs the configs that have no fingerprint. If every config has a fingerprint, Sensible runs all of them. <br/>For `skip_document`, Sensible doesn't extract the document with this document type. The catch-all document type extracts it, if the request names one. Otherwise Sensible lists it in the response's `leftovers`. |

## Mockup: portfolio extraction request

Applies to `POST /extract_from_url` and `POST /generate_upload_url` without a document type in the path.

**Today**

| key | value | description |
| :-- | :---- | :---------- |
| types (**required**) | string array | The document types in the portfolio. |
| segment_documents_with | `fingerprints`, `llm`. default: `fingerprints` | Specifies how to segment the page ranges of the documents in the portfolio. |
| fallback_type | string | If your portfolios contain unknown document types mixed with known document types, use this parameter to define a catch-all fallback document type that extracts from the unknown types using an LLM-based config. The fallback runs on pages that the portfolio's other document types don't match. You must specify the fallback in the Types parameter. |

**Proposed**

| key | value | description |
| :-- | :---- | :---------- |
| types (**required**) | string array | The document types in the portfolio. |
| segment_documents_with | `fingerprints`, `llm`. default: `fingerprints` | Specifies how to segment the page ranges of the documents in the portfolio. |
| catch_all_type | string | Extracts every leftover: pages that no document type claims, and documents that Sensible skipped because their document type's When No Fingerprint Matches setting is `skip_document`. Generally, give it an LLM-based config. You must also list it in the Types parameter. The catch-all type's own When No Fingerprint Matches setting applies: if it skips a leftover, Sensible lists the leftover in `leftovers`. |

## Mockup: extraction response

Applies to the portfolio retrieval responses, and, under the proposal, to standalone responses too.

**Today**

| key | value | description |
| :-- | :---- | :---------- |
| fallback_type | string | The fallback document type that the extraction request named in its Fallback Type parameter. Absent if the request named none. |
| errors | array of objects | Errors that affect the portfolio as a whole, and documents that Sensible skipped rather than extracted. |

`errors` items today:

| key | value | description |
| :-- | :---- | :---------- |
| documentType (**required**) | string | The document type the error is about. |
| error (**required**) | string | The error message. |
| startPage | number | Zero-based index of the first page the error is about. Absent when the error is about a config rather than a page range. |
| endPage | number | Zero-based index of the last page the error is about. Absent when the error is about a config rather than a page range. |

**Proposed**

| key | value | description |
| :-- | :---- | :---------- |
| catch_all_type | string | The catch-all document type that the request named. Absent if the request named none. |
| leftovers | array of objects | Pages and documents that Sensible didn't extract, each with the reason. Empty when Sensible extracted every page. In a standalone extraction, the request succeeds and the skipped document is the one leftover. |

`leftovers` items:

| key | value | description |
| :-- | :---- | :---------- |
| reason (**required**) | `unclaimed_pages`, `no_fingerprint_match`, `doc_type_has_no_fingerprints` | Why Sensible didn't extract these pages. <br/>For `unclaimed_pages`, no document type claimed the pages and the request named no catch-all type. <br/>For `no_fingerprint_match`, the document type's When No Fingerprint Matches setting is `skip_document` and no config's fingerprint passed. <br/>For `doc_type_has_no_fingerprints`, fingerprints segmented the portfolio, and the document type has no fingerprinted configs, so it couldn't claim any page. |
| startPage | number | Zero-based index of the first page. Absent for `doc_type_has_no_fingerprints`. |
| endPage | number | Zero-based index of the last page. Absent for `doc_type_has_no_fingerprints`. |
| documentType | string | The document type that skipped the pages. Absent for `unclaimed_pages`. |

## Open questions for engineering

- **Standalone response shape.** Today a strict standalone miss is a 400 with no extraction. Under the proposal it's a completed extraction with no `parsed_document` and one leftover. Is that the shape, and is it a breaking change for callers that rely on the 400?
- **Config-level warnings.** Today `errors` also lists each config without a fingerprint when fingerprint segmentation finds no documents. The proposal folds that into `doc_type_has_no_fingerprints`. Keep a config-level reason, or move it to a publish-time warning?
- **Aliases.** Keep `fingerprint_mode`, `fallback_to_all`, `strict`, `fallback_type`, and `errors` as deprecated aliases for a release, so existing integrations keep working?
