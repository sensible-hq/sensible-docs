# Minimal API changes: three codes and one behavior change

Status: draft for Frances's review, then for engineering. This is the smallest version of [api-changes.md](api-changes.md) that still answers what a client can't work out on its own. It's the version a senior engineer who wants to keep the API small could accept: no prose in payloads, no fingerprint counts, no new names for existing values.

## TL;DR

| # | Change | Where | Compatibility |
| --- | --- | --- | --- |
| 1 | `reason` code on each portfolio error | `errors[]` | Additive |
| 2 | `selection` code on each classification summary entry for a config that ran | Standalone `classification_summary`, portfolio `classificationSummary` | Additive |
| 3 | `fallback` object with a `reason` code on documents the fallback type extracted | Portfolio `documents[]` | Additive |
| 4 | Send documents that strict mode skips to the fallback type, when the request names one | LLM-segmented portfolios | Behavior change, limited to requests with `fallback_type` (shipped 2026-11-16) |

Codes only, no messages: the docs explain each code once.

## What's left out, and why

| Left out | Instead |
| --- | --- |
| `message` text on codes | One docs table per code. Prose in payloads has to be maintained and can't be reworded once clients depend on it |
| Fingerprint match counts | Debug fingerprints in the SenseML editor. The engine already limits per-matcher detail to golden extractions so it stays out of webhook payloads (`extract.ts`) |
| `documentType` on summary entries | Look the config name up in the request's types |
| Listing skipped configs in portfolio summaries | Doc types can have hundreds of configs. `selection` says why the listed configs ran |
| An `errors` entry for pages a strict fallback type drops | The docs teach a page-gap check (below) |
| A clearer alias for `fallback_to_all` | The docs explain `fallback_to_all` by what it does |

## What a client can't work out today, and which change fixes it

- **Why a config ran.** When every config has a fingerprint, "every fingerprint passed" and "none passed, so all ran" leave the same configs in the summary. Change 2.
- **Why a fallback document is there.** `documentType == fallback_type` covers several cases, and in LLM mode the LLM can also assign pages to the fallback type directly. Change 3.
- **Which error is which, without matching message text.** Change 1.

## Change 1: `errors[].reason`

| `reason` | Meaning |
| --- | --- |
| `strict_no_fingerprint_match` | The document's type has Fingerprint Mode `strict`, no config's fingerprint passed, and nothing else extracted the document |
| `strict_no_fingerprinted_configs` | The document's type has Fingerprint Mode `strict` and no config with a fingerprint, so it can't extract any document |
| `doc_type_has_no_fingerprints` | Fingerprint segmentation: no config in the doc type has a fingerprint, so it can't claim any page |
| `config_has_no_fingerprints` | Fingerprint segmentation found no documents, and this config has no fingerprint |

`documentType`, `startPage`, `endPage`, and `error` are unchanged, including the message text. Clients should treat an unknown `reason` as a generic error, because Sensible may add values.

## Change 2: `selection` on summary entries for configs that ran

| `selection` | Meaning |
| --- | --- |
| `fingerprint_passed` | This config's fingerprint passed. Sensible ran only the configs whose fingerprints passed |
| `ran_configs_missing_fingerprints` | No fingerprint passed, and Fingerprint Mode is `fallback_to_all`, so Sensible ran the configs without fingerprints |
| `ran_all_configs` | No fingerprint passed, every config has one, and Fingerprint Mode is `fallback_to_all`, so Sensible ran all of them |
| `no_fingerprinted_configs` | No config in the doc type has a fingerprint, so Sensible ran all of them |
| `segmentation_fingerprint` | Fingerprint segmentation found this document with this config's fingerprint |

Strict mode has no value here, because when it acts the doc type extracts nothing. It appears in change 1 or change 3 instead. Standalone summaries keep listing skipped configs without `selection`, as they do today.

## Change 3: `fallback.reason`

Present only on documents the fallback type extracted.

| `reason` | Meaning |
| --- | --- |
| `assigned_by_llm` | LLM segmentation: the LLM assigned the pages to the fallback type itself, so the fallback type's configs were chosen like any doc type's |
| `unclaimed_pages` | No doc type in the request claimed the pages: no fingerprint matched them, or the LLM assigned them to a type outside the request |
| `strict_no_fingerprint_match` | Change 4: the document's type skipped it in strict mode because no fingerprint passed |
| `strict_no_fingerprinted_configs` | Change 4: the document's type skipped it because it's strict and has no fingerprinted configs |

## Change 4: strict-skipped documents go to the fallback type

Today, in an LLM-segmented portfolio, a document that strict mode skips goes into `errors`, even when the request names a fallback type (`llm-classifier.ts:129-138` on engine `main` `332514891`; run `142f3f70`).

After the change, Sensible extracts it with the fallback type's configs, the same ones it uses for unclaimed pages (`fallbackConfigs` in `multi-extract.ts`). The document carries `fallback.reason`, and no `errors` entry. If the fallback type can't extract it either, because the fallback type is itself strict, the `errors` entry stays exactly as today.

Fingerprint segmentation is unaffected: strict mode can't skip a document there, because the fingerprint that found the document chose its config.

## Mockup: the docs

### `portfolio.md`, "Fingerprints in LLM mode"

The table stays as on the docs PR. The sentence under it changes, and one sentence about the new code is added:

> | Fingerprint test results | `fallback_to_all` (default) | `strict` |
> | --- | --- | --- |
> | One or more configs' fingerprints pass | Sensible runs the configs that pass, and skips the configs without fingerprints. | Same as `fallback_to_all`. |
> | No fingerprint passes, and some configs have no fingerprint | Sensible runs the configs without fingerprints. | Sensible skips the document. |
> | No fingerprint passes, and every config has a fingerprint | Sensible runs all the configs. | Sensible skips the document. |
> | No config has a fingerprint | Sensible runs all the configs. | Sensible skips every document of the document type. |
>
> If you name a fallback document type, Sensible extracts the documents that strict mode skips using the fallback type. Otherwise, Sensible reports each one in the response's `errors` array. Each extracted document's classification summary says how Sensible chose its config, in the `selection` field. For the values, see [Reading a portfolio response](#reading-a-portfolio-response).

### `portfolio.md`, new section "Reading a portfolio response"

> ### Reading a portfolio response
>
> Besides each document's extracted data, the response tells you how Sensible handled each part of the portfolio:
>
> - **Which configs ran on a document, and why.** Each entry in the document's `classificationSummary` has a `selection` code. For example, `ran_configs_missing_fingerprints` means that no fingerprint passed, so Sensible ran the document type's configs without fingerprints.
> - **Why a document went to the fallback type.** The document has a `fallback` object with a `reason` code. For example, `strict_no_fingerprint_match` means that the document's own type skipped it in strict Fingerprint Mode.
> - **What Sensible couldn't extract.** Each item in `errors` has a `reason` code. For example, `strict_no_fingerprinted_configs` means that a document type is in strict mode but none of its configs has a fingerprint, so it can't extract any document.
>
> For every code, see the [Extraction API reference](ref:...).
>
> **Check for pages Sensible didn't extract.** A fallback document type in strict mode doesn't report the pages it skips. To find them, compare the response's `page_count` with the documents' page ranges: pages that no document covers and no `errors` item names weren't extracted.

### `fingerprint-mode.md`

The table's "Normal mode" column becomes `fallback_to_all`, with one sentence: "`fallback_to_all` runs the configs without fingerprints, not all configs, unless every config has a fingerprint." The "Portfolio files" section links to "Fingerprints in LLM mode", unchanged from the docs PR.

### API reference

The three code tables above, as enums in `reference/openapi_extraction.json`: `reason` on `PortfolioError`, `selection` on the `Classification` and `ClassificationPortfolio` items, and a new `fallback` object on the portfolio document schema. `PortfolioFallbackType`'s description adds: "Also extracts documents that their own document type skips in strict Fingerprint Mode."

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
            "selection": "fingerprint_passed"                  /* new */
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
            "selection": "ran_configs_missing_fingerprints"    /* new */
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
      "error": "No fingerprints match for this PDF and fingerprint_mode is set to strict"
    }
  ]
}
```

Both `error` messages are unchanged and identical. Only `reason` tells the misconfigured letters type apart from the appraisal mismatch.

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
        "reason": "strict_no_fingerprint_match"
      },
      "output": {
        "classificationSummary": [
          {
            "configuration": "catch_all",
            "score": { "score": 6, "coverage": 1, "fieldsPresent": 6, "penalties": 0 },
            "selection": "no_fingerprinted_configs"            /* new */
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
        "reason": "strict_no_fingerprinted_configs"
      },
      "output": {
        "classificationSummary": [
          {
            "configuration": "catch_all",
            "score": { "score": 3, "coverage": 1, "fieldsPresent": 3, "penalties": 0 },
            "selection": "no_fingerprinted_configs"            /* new */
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
- `portfolio.md`: the new "Reading a portfolio response" section; the Fallback section mentions strict-skipped documents.
- `fingerprint-mode.md`: the `fallback_to_all` rename in the table.
- The API spec: the three enums and the `fallback` object.
- A changelog entry for the behavior change.

## Open questions for engineering

- **`assigned_by_llm`.** Is it worth telling apart from `unclaimed_pages`? It's the case where the LLM chose the fallback type itself, which today's response can't distinguish.
- **Change 4 and early adopters.** Has anyone combined `fallback_type` with a strict doc type since 2026-11-16?
- **The strict fallback type's silent drop.** Is the docs page-gap check enough, or is that worth one more `errors` reason?
