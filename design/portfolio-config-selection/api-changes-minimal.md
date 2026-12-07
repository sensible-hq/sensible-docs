# Minimal API changes: three codes with messages, and one behavior change

Status: draft for Frances's review, then for engineering. This is the smallest version of [api-changes.md](api-changes.md) that still answers what a client can't work out on its own. It's the version a senior engineer who wants to keep the API small could accept: no fingerprint count fields, no new names for existing values. Each code comes with a message string in the response, so the docs don't have to list and explain the codes.

## TL;DR

| # | Change | Where | Compatibility |
| --- | --- | --- | --- |
| 1 | `reason` code on each portfolio error, explained by the existing `error` message | `errors[]` | Additive. One case gets a new, more specific `error` message |
| 2 | `selection` code and `message` on each classification summary entry for a config that ran | Standalone `classification_summary`, portfolio `classificationSummary` | Additive |
| 3 | `fallback` object with a `reason` code and `message` on documents the fallback type extracted | Portfolio `documents[]` | Additive |
| 4 | Send documents that strict mode skips to the fallback type, when the request names one | LLM-segmented portfolios | Behavior change, limited to requests with `fallback_type` (shipped 2026-11-16) |
| 5 | Report pages that a strict fallback type skips, in `errors` with reason `strict_fallback_type_skipped`, instead of dropping them silently | `errors[]` | Additive: a new item where today there's none |

Each code is for programs to branch on, and each message is for people to read. The docs explain how to read the response, not what each code means.

## What's left out, and why

| Left out | Instead |
| --- | --- |
| Fingerprint match counts | Debug fingerprints in the SenseML editor. The engine already limits per-matcher detail to golden extractions so it stays out of webhook payloads (`extract.ts`) |
| `documentType` on summary entries | Look the config name up in the request's types |
| Listing skipped configs in portfolio summaries | Doc types can have hundreds of configs. `selection` says why the listed configs ran |
| A clearer alias for `fallback_to_all` | The docs explain `fallback_to_all` by what it does |

## What a client can't work out today, and which change fixes it

- **Why a config ran.** When every config has a fingerprint, "every fingerprint passed" and "none passed, so all ran" leave the same configs in the summary. Change 2.
- **Why a fallback document is there.** `documentType == fallback_type` covers several cases, and in LLM mode the LLM can also assign pages to the fallback type directly. Change 3.
- **Which error is which, without matching message text.** Change 1.
- **That pages were dropped.** A strict fallback type skips pages without any trace in the response, and few clients will think to compare page counts. Change 5.

## Change 1: `errors[].reason`

The existing `error` field carries the message, so this change adds only the code.

| `reason` | When | `error` message |
| --- | --- | --- |
| `strict_no_fingerprint_match` | The document's type has Fingerprint Mode `strict`, no config's fingerprint passed, and nothing else extracted the document | Unchanged: "No fingerprints match for this PDF and fingerprint_mode is set to strict" |
| `strict_no_fingerprinted_configs` | The document's type has Fingerprint Mode `strict` and no config with a fingerprint, so it can't extract any document | New, replacing the message above for this case: "Document type {doc type} has fingerprint_mode set to strict but no config with a fingerprint, so it can't extract any document; add a fingerprint to a config or set fingerprint_mode to fallback_to_all" |
| `doc_type_has_no_fingerprints` | Fingerprint segmentation: no config in the doc type has a fingerprint, so it can't claim any page | Unchanged: "Document type has no fingerprints, so it cannot match any page when segmenting documents with fingerprints; add fingerprints or segment documents with LLM" |
| `config_has_no_fingerprints` | Fingerprint segmentation found no documents, and this config has no fingerprint | Unchanged: "Configuration {config} has no fingerprints, so it cannot match any page when segmenting documents with fingerprints; add fingerprints or segment documents with LLM" |
| `strict_fallback_type_skipped` | Change 5: the fallback type has Fingerprint Mode `strict`, and none of its configs' fingerprints passed on pages it would have extracted | New: "Fallback type {fallback} has fingerprint_mode set to strict and no config's fingerprint passed for pages {start}-{end}, so Sensible didn't extract them" |

`documentType`, `startPage`, and `endPage` are unchanged. Clients should treat an unknown `reason` as a generic error, because Sensible may add values.

## Change 2: `selection` on summary entries for configs that ran

| `selection` | `message` |
| --- | --- |
| `fingerprint_passed` | "This config's fingerprint passed. Sensible ran the {ran} configs whose fingerprints passed, and skipped the other {skipped} configs in {doc type}." |
| `ran_configs_missing_fingerprints` | "None of the {fingerprinted} fingerprinted configs in {doc type} passed. Fingerprint Mode is fallback_to_all, so Sensible ran the {ran} configs without fingerprints, including this one." |
| `ran_all_configs` | "None of the {ran} configs in {doc type} passed its fingerprint, and every config has one. Fingerprint Mode is fallback_to_all, so Sensible ran all of them." |
| `no_fingerprinted_configs` | "No config in {doc type} has a fingerprint, so Sensible ran all its configs ({ran})." |
| `segmentation_fingerprint` | "Fingerprint segmentation found pages {start}-{end} with this config's fingerprint." |

Strict mode has no value here, because when it acts the doc type extracts nothing. It appears in change 1 or change 3 instead. Standalone summaries keep listing skipped configs without `selection`, as they do today.

## Change 3: `fallback.reason`

Present only on documents the fallback type extracted.

| `reason` | When | `message` |
| --- | --- | --- |
| `assigned_by_llm` | LLM segmentation: the LLM assigned the pages to the fallback type itself, so the fallback type's configs were chosen like any doc type's | "The LLM assigned pages {start}-{end} to the fallback type {fallback}." |
| `unclaimed_pages` | No doc type in the request claimed the pages | Fingerprint segmentation: "No fingerprint matched pages {start}-{end}, so Sensible extracted them with the fallback type {fallback}." LLM segmentation: "The LLM assigned pages {start}-{end} to a document type outside the request, so Sensible extracted them with the fallback type {fallback}." |
| `strict_no_fingerprint_match` | Change 4: the document's type skipped it in strict mode because no fingerprint passed | "The LLM assigned pages {start}-{end} to {doc type}, but no config's fingerprint passed and its Fingerprint Mode is strict, so Sensible extracted them with the fallback type {fallback}." |
| `strict_no_fingerprinted_configs` | Change 4: the document's type skipped it because it's strict and has no fingerprinted configs | "The LLM assigned pages {start}-{end} to {doc type}, which has Fingerprint Mode strict but no config with a fingerprint, so Sensible extracted them with the fallback type {fallback}." |

## Change 4: strict-skipped documents go to the fallback type

Today, in an LLM-segmented portfolio, a document that strict mode skips goes into `errors`, even when the request names a fallback type (`llm-classifier.ts:129-138` on engine `main` `332514891`; run `142f3f70`).

After the change, Sensible extracts it with the fallback type's configs, the same ones it uses for unclaimed pages (`fallbackConfigs` in `multi-extract.ts`). The document carries `fallback.reason`, and no `errors` entry. If the fallback type can't extract it either, because the fallback type is itself strict, the `errors` entry stays exactly as today.

Fingerprint segmentation is unaffected: strict mode can't skip a document there, because only the configs whose fingerprints found the document run on it, and Sensible keeps the highest-scoring one.

## Change 5: report pages a strict fallback type skips

Today, a fallback type in strict mode runs no configs on the pages it's given (`fallbackConfigs` returns none, `multi-extract.ts:500`), and the response says nothing: no document, no `errors` item (run `4ecee0ff`). A client only finds out by comparing `page_count` with the documents' page ranges, which most won't think to do.

After the change, each run of pages that the fallback type would have extracted gets an `errors` item:

```json
{
  "documentType": "other_documents",
  "startPage": 0,
  "endPage": 0,
  "reason": "strict_fallback_type_skipped",
  "error": "Fallback type other_documents has fingerprint_mode set to strict and no config's fingerprint passed for pages 0-0, so Sensible didn't extract them"
}
```

This applies wherever the fallback type would have run: unclaimed pages in fingerprint segmentation, pages the LLM assigns to a type outside the request, and, with change 4, documents that their own type skipped in strict mode. For that last case, the `errors` item keeps the original type's reason, `strict_no_fingerprint_match` or `strict_no_fingerprinted_configs`, so it names the first cause.

## Mockup: the docs

### Fingerprint Mode table: standalone documents, and each document in an LLM-segmented portfolio

How Sensible chooses configs is the same for a standalone extraction and for each document in an LLM-segmented portfolio. The table also covers the fallback type's pages in a fingerprint-segmented portfolio, where no fingerprint has passed by definition, so only the last three rows apply. Only what happens to a skipped document differs between standalone and portfolio, and the sentences under the table cover that. The table could live on `fingerprint-mode.md`, replacing its standalone table, with `portfolio.md` linking to it.

> | Fingerprint test results | Standard (`fallback_to_all`, the default) | Strict (`strict`) |
> | --- | --- | --- |
> | One or more configs' fingerprints pass | Sensible runs the configs that pass, and skips the configs without fingerprints. | Same as Standard. |
> | No fingerprint passes, and some configs have no fingerprint | Sensible runs the configs without fingerprints. | Sensible doesn't extract the document. |
> | No fingerprint passes, and every config has a fingerprint | Sensible runs all the configs. | Sensible doesn't extract the document. |
> | No config has a fingerprint | Sensible runs all the configs. | Sensible doesn't extract any document of the document type. |
>
> When strict mode doesn't extract a document:
>
> - In a standalone extraction, the request fails with a 400 error.
> - In a portfolio, Sensible extracts the document using the fallback document type, if you name one. Otherwise, Sensible reports it in the response's `errors` array.
>
> Each extracted document's classification summary says how Sensible chose its config. For more information, see [Reading a portfolio response](#reading-a-portfolio-response).

### Fingerprint table: fingerprint-segmented portfolios

In a fingerprint-segmented portfolio, fingerprints do a different job: their portfolio-syntax page tests (`first`, `last`, `every`, `any`) find where each document starts and ends, and only the configs whose fingerprints find a document run on it, usually one; if several match the same pages, the highest score wins. Fingerprint Mode only matters for the fallback document type. This table shows the minimal proposal, with change 5; today's behavior differs only where noted.

> | Situation | Standard (`fallback_to_all`, the default) | Strict (`strict`) |
> | --- | --- | --- |
> | A config's fingerprint matches pages | Sensible extracts those pages as one document using the config whose fingerprint matched. Only if more than one config's fingerprint matches the same pages, from one document type or several, does Sensible run all of them and keep the extraction with the highest score. That's rare, and usually means two fingerprints overlap, for example a fingerprint in standalone syntax, which segmentation treats as `"page": "any"`. | Same as Standard. |
> | A document type has no fingerprinted configs | The document type can't claim any page. Sensible reports it in `errors`. | Same as Standard. |
> | No fingerprint matches some pages, and the request names no fallback type | Sensible doesn't extract the pages. To find them, compare the documents' `startPage` and `endPage` with the response's `page_count`: pages outside every document's range weren't extracted. | Same as Standard. |
> | No fingerprint matches some pages, and the request names a fallback type | The fallback type extracts each run of unmatched pages that has text, using its configs without fingerprints, or all its configs if every one has a fingerprint. | **The fallback type's own setting.** If the fallback type is strict, it extracts nothing, and Sensible reports the pages in `errors` (change 5; today they're dropped without a report). |
>
> A fallback type's fingerprinted configs also take part in segmentation, like any document type's. If one of their fingerprints matches pages, the fallback type claims those pages as a regular document.

### `portfolio.md`, new section "Reading a portfolio response"

> ### Reading a portfolio response
>
> Besides each document's extracted data, the response says how Sensible handled each part of the portfolio. Each item below has a `message` that explains it, and a code you can branch on in your code:
>
> - **Which configs ran on a document, and why:** each entry in the document's `classificationSummary` has a `selection` code and a `message`.
> - **Why a document went to the fallback type:** the document has a `fallback` object with a `reason` code and a `message`.
> - **What Sensible couldn't extract:** each item in `errors` has a `reason` code and an `error` message.

### `fingerprint-mode.md`

The table's "Normal mode" column becomes `fallback_to_all`, with one sentence: "`fallback_to_all` runs the configs without fingerprints, not all configs, unless every config has a fingerprint." The "Portfolio files" section links to "Fingerprints in LLM mode", unchanged from the docs PR.

### API reference

The codes as enums in `reference/openapi_extraction.json`, with the field descriptions pointing to the messages rather than defining each value: `reason` on `PortfolioError`, `selection` and `message` on the `Classification` and `ClassificationPortfolio` items, and a new `fallback` object, with `reason` and `message`, on the portfolio document schema. `PortfolioFallbackType`'s description adds: "Also extracts documents that their own document type skips in strict Fingerprint Mode."

## Sample responses

The loan file from the docs scenario, segmented with an LLM. `appraisals` is strict, and its configs are layout-based form configs. `letters_of_explanation` is strict by mistake, with one config and no fingerprint. Trimmed to the fields that matter; new fields are marked `/* new */`.

### Without a fallback type

```json
{
  "segment_documents_with": "llm",
  "documents": [
    {
      "documentType": "bank_statements",
      "configuration": "chase",
      "startPage": 0,
      "endPage": 5,
      "output": {
        "classificationSummary": [
          {
            "configuration": "chase",
            "score": { "score": 14, "coverage": 1, "fieldsPresent": 14, "penalties": 0 },
            "selection": "fingerprint_passed",                 /* new */
            "message": "This config's fingerprint passed. Sensible ran the 1 config whose fingerprint passed, and skipped the other 2 configs in bank_statements."  /* new */
          }
        ]
      }
    },
    {
      "documentType": "bank_statements",
      "configuration": "any_bank",
      "startPage": 6,
      "endPage": 9,
      "output": {
        "classificationSummary": [
          {
            "configuration": "any_bank",
            "score": { "score": 9, "coverage": 0.9, "fieldsPresent": 9, "penalties": 0 },
            "selection": "ran_configs_missing_fingerprints",   /* new */
            "message": "None of the 2 fingerprinted configs in bank_statements passed. Fingerprint Mode is fallback_to_all, so Sensible ran the 1 config without a fingerprint, including this one."  /* new */
          }
        ]
      }
    }
  ],
  "errors": [
    {
      "documentType": "appraisals",
      "startPage": 11,
      "endPage": 38,
      "reason": "strict_no_fingerprint_match",                 /* new */
      "error": "No fingerprints match for this PDF and fingerprint_mode is set to strict"
    },
    {
      "documentType": "letters_of_explanation",
      "startPage": 39,
      "endPage": 39,
      "reason": "strict_no_fingerprinted_configs",             /* new */
      "error": "Document type letters_of_explanation has fingerprint_mode set to strict but no config with a fingerprint, so it can't extract any document; add a fingerprint to a config or set fingerprint_mode to fallback_to_all"  /* new message */
    }
  ]
}
```

Today both items have the first item's message, so the misconfigured letters type looks like an appraisal mismatch.

### With a fallback type (change 4)

The same request with `"fallback_type": "other_documents"`, whose only config, `catch_all`, is LLM-based. The bank statements are as above.

```json
{
  "segment_documents_with": "llm",
  "fallback_type": "other_documents",
  "documents": [
    /* bank_statements, pages 0-5 and 6-9, as above */
    {
      "documentType": "other_documents",
      "configuration": "catch_all",
      "startPage": 11,
      "endPage": 38,
      "fallback": {                                            /* new */
        "reason": "strict_no_fingerprint_match",
        "message": "The LLM assigned pages 11-38 to appraisals, but no config's fingerprint passed and its Fingerprint Mode is strict, so Sensible extracted them with the fallback type other_documents."
      },
      "output": {
        "classificationSummary": [
          {
            "configuration": "catch_all",
            "score": { "score": 6, "coverage": 1, "fieldsPresent": 6, "penalties": 0 },
            "selection": "no_fingerprinted_configs",           /* new */
            "message": "No config in other_documents has a fingerprint, so Sensible ran all its configs (1)."  /* new */
          }
        ]
      }
    },
    {
      "documentType": "other_documents",
      "configuration": "catch_all",
      "startPage": 39,
      "endPage": 39,
      "fallback": {                                            /* new */
        "reason": "strict_no_fingerprinted_configs",
        "message": "The LLM assigned pages 39-39 to letters_of_explanation, which has Fingerprint Mode strict but no config with a fingerprint, so Sensible extracted them with the fallback type other_documents."
      },
      "output": {
        "classificationSummary": [
          {
            "configuration": "catch_all",
            "score": { "score": 3, "coverage": 1, "fieldsPresent": 3, "penalties": 0 },
            "selection": "no_fingerprinted_configs",           /* new */
            "message": "No config in other_documents has a fingerprint, so Sensible ran all its configs (1)."  /* new */
          }
        ]
      }
    }
  ],
  "errors": []
}
```

Today the same request returns the first response's `errors` and no fallback documents (run `142f3f70`). Scores and page ranges in both samples are illustrative.

## Docs that change if engineering ships this

- The docs PR's sentence "Sensible doesn't extract a document that strict mode skips using the fallback document type" is reversed, and the `llm_strict_skip_not_fallback` evidence record is re-run and marked contradicted.
- `portfolio.md`: the new "Reading a portfolio response" section, which points to the messages instead of listing codes; the Fallback section mentions strict-skipped documents.
- `fingerprint-mode.md`: the `fallback_to_all` rename in the table.
- The API spec: the three enums and the `fallback` object.
- A changelog entry for the behavior change.

## Open questions for engineering

- **`assigned_by_llm`.** Is it worth telling apart from `unclaimed_pages`? It's the case where the LLM chose the fallback type itself, which today's response can't distinguish.
- **Change 4 and early adopters.** Has anyone combined `fallback_type` with a strict doc type since 2026-11-16?
