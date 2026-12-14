# API changes: showing how fingerprints chose each config

Status: draft for Frances's review, then for engineering. For the smallest version, with codes only and the one behavior change, see [api-changes-minimal.md](api-changes-minimal.md). This is only the API surface of [proposal-compatible.md](proposal-compatible.md), with one change from it: the per-document `configSelection` object is dropped, and its information goes into the existing classification summary instead.

## Summary

| # | Change | Where | Compatibility |
| --- | --- | --- | --- |
| 1 | Add the doc type and fingerprint match counts to the portfolio classification summary's entries, which list only the configs that ran | `documents[].output.classificationSummary` | Additive: new fields, no new entries |
| 2 | Add `selection` and `message` to each summary entry for a config that ran, saying why it ran, in which Fingerprint Mode, and how many configs were skipped | Standalone `classification_summary`, portfolio `classificationSummary` | Additive |
| 3 | Add `reason` to each portfolio `errors` item | `errors[]` | Additive. Two cases get new `error` messages (see the table) |
| 4 | Add `fallback`, with `reason` and `message`, to documents the fallback type extracted | `documents[]` | Additive |
| 5 | Accept `run_configs_missing_fingerprints` as an alias of `fallback_to_all` | Document type `schema.fingerprint_mode` | Additive. Reads return the stored value |
| 6 | Send documents that strict mode skips to the fallback type, when the request names one | Portfolio extraction | Behavior change, limited to requests that use `fallback_type` (shipped 2026-11-16) |
| 7 | Report pages a strict fallback type skips, instead of dropping them silently | `errors[]` | Additive: a new item where today there's none |

Unchanged: the standalone strict-mode 400 and its message. The field names `fingerprint_mode`, `fallback_type`, and `errors`.

## Today's classification summaries

Live runs on 2026-12-02. The doc type has `anyco` (layout, fingerprinted) and `any_insurer` (LLM, no fingerprint).

**Standalone** (`classification_summary`). Every config is listed. A config that ran has a `score`; a skipped config doesn't. `fingerprints_present` is left out when nothing matched. Despite their names, `fingerprints` is the number of matches in the config's Tests parameter, and `fingerprints_present` is the number of lines those matches were found on, so it can exceed `fingerprints` (see change 1).

```json
"classification_summary": [
  { "configuration": "anyco", "fingerprints": 2, "fingerprints_present": 2,
    "score": { "value": 2, "fields_present": 2, "penalties": 0 } },
  { "configuration": "any_insurer" }
]
```

**Portfolio** (`documents[].output.classificationSummary`, run `9f7a9ca3`). Only the configs that ran, with no fingerprint information. The spec says: "The summary doesn't return fingerprints information for portfolio extractions."

```json
"classificationSummary": [
  { "configuration": "anyco",
    "score": { "score": 2, "coverage": 1, "fieldsPresent": 2, "penalties": 0 } }
]
```

## Change 1: fingerprint counts on the configs that ran

A document type can have hundreds of configs, so the portfolio summary keeps listing only the configs that ran, as it does today. Skipped configs aren't listed. Their number is in the `message` of change 2.

| key | value | description |
| :-- | :---- | :---------- |
| configuration | string | Unchanged. |
| documentType | string | New. The config's document type. Needed in fingerprint segmentation, where one document's candidates can come from more than one document type (see the example below). |
| score | object | Unchanged. |
| fingerprintMatches | integer | New. The number of matches in this config's fingerprint, that is, the elements of its Tests parameter. Absent if the config has no fingerprint. |
| fingerprintMatchesFound | integer | New. The number of those matches that Sensible found in the document. The config passes when this is 50% or more of `fingerprintMatches`. Absent if the config has no fingerprint. |

The standalone summary already lists every config, including skipped ones, and keeps doing so. Only its entries for configs that ran get the change 2 fields.

**Why new names instead of the standalone `fingerprints` and `fingerprints_present`.** A fingerprint is the whole set of matches, so "fingerprints" is the wrong unit, and the standalone counts don't measure what their names suggest. `fingerprints_present` counts every line a found match occurs on, not the matches found: a config with 3 matches, 2 of them found, and one of those on 2 lines, returned `"fingerprints": 3, "fingerprints_present": 5` (run `4d9112b3`; engine `fingerprints.ts:70-72` counts `fingerprintSuccesses.flat()`). The standalone fields can't be renamed, so:

- Portfolios get the new, correctly named fields above.
- Standalone summaries could gain `fingerprint_matches` and `fingerprint_matches_found` beside the old fields, which stay as they are.
- The spec's descriptions of the old fields are corrected to say what they count.

### Example: a fingerprint-segmented portfolio

Run `a4dc5deb` (2026-12-02), on `assets/pdfs/portfolio_fallback.pdf`: an invoice, a car insurance quote, a bank statement, and a loss run, one page each. The request segments with fingerprints and names three doc types, renamed here for readability:

| Doc type | Configs | Fingerprint |
| --- | --- | --- |
| `auto_insurance_quotes` | `anyco_quote` | Portfolio syntax: a `first` test and a `last` test |
| `loss_run_reports` | `acme` | Portfolio syntax: a `first` test and a `last` test |
| `insurance_quotes`, the fallback type | `anyco` | Standalone syntax, 2 matches, which segmentation treats as `"page": "any"` |
| | `any_insurer` | None |

**Today.** Configs only, no doc types, no fingerprint data:

```json
"documents": [
  {
    "documentType": "insurance_quotes",
    "configuration": "any_insurer",
    "startPage": 0,
    "endPage": 0,
    "output": {
      "classificationSummary": [
        {
          "configuration": "any_insurer",
          "score": { "score": 0, "coverage": 0, "fieldsPresent": 0, "penalties": 0 }
        }
      ]
    }
  },
  {
    "documentType": "auto_insurance_quotes",
    "configuration": "anyco_quote",
    "startPage": 1,
    "endPage": 1,
    "output": {
      "classificationSummary": [
        {
          "configuration": "anyco",
          "score": { "score": 2, "coverage": 1, "fieldsPresent": 2, "penalties": 0 }
        },
        {
          "configuration": "anyco_quote",
          "score": { "score": 5, "coverage": 1, "fieldsPresent": 5, "penalties": 0 }
        }
      ]
    }
  }
  /* pages 2 and 3: the bank statement (fallback, any_insurer) and the loss run (acme), alike */
]
```

The page 1 summary lists two configs from two doc types: `anyco_quote` from `auto_insurance_quotes`, and `anyco` from the fallback type, whose `"page": "any"` fingerprint also matched the quote. Nothing in the summary says that `anyco` belongs to a different doc type, or why either config ran. The higher score won, so the document is an `auto_insurance_quotes` document.

**Proposed.**

```json
"documents": [
  {
    "documentType": "insurance_quotes",
    "configuration": "any_insurer",
    "startPage": 0,
    "endPage": 0,
    "fallback": {                                                /* new, change 4 */
      "reason": "unclaimed_pages",
      "message": "No fingerprint matched pages 0-0, so Sensible extracted them with the fallback type insurance_quotes."
    },
    "output": {
      "classificationSummary": [
        {
          "configuration": "any_insurer",
          "documentType": "insurance_quotes",                    /* new */
          "score": { "score": 0, "coverage": 0, "fieldsPresent": 0, "penalties": 0 },
          "selection": "ran_configs_missing_fingerprints",       /* new */
          "message": "None of the 1 fingerprinted configs in insurance_quotes passed. Fingerprint Mode is fallback_to_all, so Sensible ran the 1 config without a fingerprint, including this one."  /* new */
        }
      ]
    }
  },
  {
    "documentType": "auto_insurance_quotes",
    "configuration": "anyco_quote",
    "startPage": 1,
    "endPage": 1,
    "output": {
      "classificationSummary": [
        {
          "configuration": "anyco",
          "documentType": "insurance_quotes",                    /* new */
          "fingerprintMatches": 2,                               /* new */
          "fingerprintMatchesFound": 2,                          /* new */
          "score": { "score": 2, "coverage": 1, "fieldsPresent": 2, "penalties": 0 },
          "selection": "segmentation_fingerprint",               /* new */
          "message": "Fingerprint segmentation found pages 1-1 with this config's fingerprint (2 of 2 matches)."  /* new */
        },
        {
          "configuration": "anyco_quote",
          "documentType": "auto_insurance_quotes",               /* new */
          "fingerprintMatches": 2,                               /* new */
          "fingerprintMatchesFound": 2,                          /* new */
          "score": { "score": 5, "coverage": 1, "fieldsPresent": 5, "penalties": 0 },
          "selection": "segmentation_fingerprint",               /* new */
          "message": "Fingerprint segmentation found pages 1-1 with this config's fingerprint (2 of 2 matches)."  /* new */
        }
      ]
    }
  }
  /* page 2, the bank statement: like page 0. Page 3, the loss run: one acme entry, "segmentation_fingerprint", 2 of 2 matches */
]
```

In fingerprint segmentation, `fingerprintMatches` counts the elements of the Tests parameter, as everywhere else. In portfolio syntax each element is a page test, such as `first` or `last`, holding its own Match objects. `fingerprintMatchesFound` counts the tests that classified a page of this document, which is the definition the open question asks engineering to confirm.

**Why the portfolio summary lacks this today, and what it costs.** It's not a technical limitation. The portfolio computes the same fingerprint results and drops them before the summary is built, in three places on engine `main`:

- In LLM mode, `getLLMPortfolioDocumentRange` calls the same `filterConfigurationsOnFingerprints` as standalone, then keeps only the passing configs' names (`llm-classifier.ts:122-127`). Fingerprint segmentation likewise passes on only `{documentType, configuration}` per document.
- `extractSubDocument` calls the shared summary builder, `extractionPipelineToOutput`, with `undefined` for the failed configs, where standalone passes them (`multi-extract.ts:134-140`, `extract.ts:618`). Its extractions come from `extractConfiguration` without fingerprint fields attached.
- Standalone summaries are serialized by `classificationSummaryResponse` (`entity.ts:1182`), which adds the fingerprint counts. Portfolio summaries are returned as the engine's raw object, which is why their score uses `score`, `coverage`, and `fieldsPresent`.

So in LLM mode, change 1 means keeping data the engine already has. In fingerprint segmentation it needs a definition first: the fingerprint that chose the document is a set of portfolio page tests (`first`, `last`, ...), each needing all its matches on one page, with no 50% threshold. "Fingerprints present" would count something different there than in standalone. One option is to report the tests that classified a page, out of the config's tests.

## Change 2: `selection` and `message` on each config that ran

One value per entry. In a portfolio, every entry in a document's summary gets the same `selection`, since they all ran for the same reason. The counts in `message` are the only report of the configs that didn't run.

| `selection` | Fingerprint Mode | Applies to | `message` |
| --- | --- | --- | --- |
| `fingerprint_passed` | Either | Standalone, LLM portfolios, fallback type | "This config's fingerprint passed ({found} of {total} matches). Sensible ran the {ran} configs whose fingerprints passed, and skipped the other {skipped} configs in {doc type}." |
| `ran_configs_missing_fingerprints` | `fallback_to_all` | Standalone, LLM portfolios, fallback type | "None of the {fingerprinted} fingerprinted configs in {doc type} passed. Fingerprint Mode is fallback_to_all, so Sensible ran the {ran} configs without fingerprints, including this one." |
| `ran_all_configs` | `fallback_to_all` | Standalone, LLM portfolios, fallback type | "None of the {ran} configs in {doc type} passed its fingerprint, and every config has one. Fingerprint Mode is fallback_to_all, so Sensible ran all of them." |
| `no_fingerprinted_configs` | `fallback_to_all` | Standalone, LLM portfolios, fallback type | "No config in {doc type} has a fingerprint, so Sensible ran all its configs ({ran})." |
| `segmentation_fingerprint` | Doesn't apply | Fingerprint-segmented portfolios | "Fingerprint segmentation found pages {start}-{end} with this config's fingerprint ({found} of {total} matches)." |

**Why strict mode has no value here.** When strict mode acts, the document type extracts nothing, so there's no summary to put it in. Strict mode shows up in `fallback.reason` (change 4) or `errors[].reason` (change 3). In standalone, it's the unchanged 400.

## Change 3: `reason` on portfolio `errors` items

`documentType`, `error`, `startPage`, and `endPage` are unchanged.

| `reason` | When | Fingerprint Mode | `error` message |
| --- | --- | --- | --- |
| `strict_no_fingerprint_match` | LLM segmentation: no config's fingerprint passed for a document, and the request named no fallback type. | `strict` | Unchanged: "No fingerprints match for this PDF and fingerprint_mode is set to strict" |
| `strict_no_fingerprinted_configs` | The document's type is strict and has no fingerprinted configs, so it skips every document. Today this case reports the message above. | `strict` | New: "Document type {doc type} has fingerprint_mode set to strict but no config with a fingerprint, so it can't extract any document; add a fingerprint to a config or set fingerprint_mode to fallback_to_all" |
| `strict_fallback_type_skipped` | Change 7: the fallback type is strict, and none of its configs' fingerprints passed on pages it would have extracted. | `strict`, on the fallback type | New: "Fallback type {fallback} has fingerprint_mode set to strict and no config's fingerprint passed for pages {start}-{end}, so Sensible didn't extract them" |
| `doc_type_has_no_fingerprints` | Fingerprint segmentation: no config in the document type has a fingerprint, so it can't claim any page. Not reported for the fallback type. | Doesn't apply | Unchanged: "Document type has no fingerprints, so it cannot match any page when segmenting documents with fingerprints; add fingerprints or segment documents with LLM" |
| `config_has_no_fingerprints` | Fingerprint segmentation found no documents, and this config has no fingerprint. | Doesn't apply | Unchanged: "Configuration {config} has no fingerprints, so it cannot match any page when segmenting documents with fingerprints; add fingerprints or segment documents with LLM" |

`reason` is broad on purpose: `errors` holds anything that affects the portfolio as a whole, not only fingerprint problems, so the values name causes, not features. The spec should say that Sensible may add values, and that a client should treat an unknown value as a generic error and show `error`. A candidate for a later value: in LLM segmentation, if the LLM returns a document type that isn't in the request and there's no fallback type, the engine drops the segment silently today (`llm-classifier.ts`, the `if (!docTypes[doctypeName])` branch; not tested). That could be `unknown_document_type`.

`reason` differs from the `type` field on per-document errors (`documents[].output.errors[]`, schema `ExtractionError`). `type` is a coarse category (`configuration`, `invalid`, `unexpected`); `reason` is a specific cause. The docs should say so once.

## Change 4: `fallback` on documents the fallback type extracted

Present only on documents the request's fallback type extracted. The document's classification summary then describes the fallback type's own configs.

| `reason` | When | Fingerprint Mode | `message` |
| --- | --- | --- | --- |
| `unclaimed_pages` | No document type claimed the pages. | Doesn't apply | Fingerprint segmentation: "No fingerprint matched pages {start}-{end}, so Sensible extracted them with the fallback type {fallback}." LLM segmentation: "The LLM didn't assign pages {start}-{end} to any other document type, so Sensible extracted them with the fallback type {fallback}." |
| `strict_no_fingerprint_match` | Change 6: the document's type skipped it in strict mode. | `strict`, on the original type | "The LLM assigned pages {start}-{end} to {doc type}, but no config's fingerprint passed and its Fingerprint Mode is strict, so Sensible extracted them with the fallback type {fallback}." |
| `strict_no_fingerprinted_configs` | Change 6: the document's type is strict with no fingerprinted configs. | `strict`, on the original type | "The LLM assigned pages {start}-{end} to {doc type}, which has Fingerprint Mode strict but no config with a fingerprint, so Sensible extracted them with the fallback type {fallback}." |

## Change 5: alias for `fallback_to_all`

| key | value | description |
| :-- | :---- | :---------- |
| fingerprint_mode | `run_configs_missing_fingerprints`, `fallback_to_all`, `strict`. default: `run_configs_missing_fingerprints` | What Sensible does with a document when none of the document type's configs' fingerprints pass. `fallback_to_all` is the same as `run_configs_missing_fingerprints`, under its earlier name; writes accept both, and reads return the value as stored. |

## Sample responses

All three use the loan file from the docs scenario, segmented with an LLM. Pages are zero-based. Existing fields are trimmed to the ones that matter here. New fields are marked `/* new */`. Summaries list only the configs that ran, as today. Values such as scores and page ranges are illustrative.

| Pages | Document | Doc type: configs |
| --- | --- | --- |
| 0-5 | Chase statement | `bank_statements`: `chase`, `wells_fargo` (layout, fingerprinted), `any_bank` (LLM, no fingerprint) |
| 6-9 | Credit union statement | `bank_statements` |
| 10 | Pay stub | `pay_stubs`: `any_payroll` (LLM, no fingerprint) |
| 11-38 | Narrative appraisal | `appraisals`: `form_1004`, `form_1073` (layout, fingerprinted) |
| 39 | Borrower's letter | `letters_of_explanation`: `any_letter` (LLM, no fingerprint) |

### Scenario 1: every doc type in `fallback_to_all` mode

Everything extracts. The appraisal's summary shows that both form configs failed their fingerprints and ran anyway. The Chase statement's summary lists only `chase`, and its message says the other 2 configs were skipped.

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
            "fingerprintMatches": 3,              /* new */
            "fingerprintMatchesFound": 3,         /* new */
            "score": {
              "score": 14,
              "coverage": 1,
              "fieldsPresent": 14,
              "penalties": 0
            },
            "selection": "fingerprint_passed",    /* new */
            "message": "This config's fingerprint passed (3 of 3 matches). Sensible ran the 1 config whose fingerprint passed, and skipped the other 2 configs in bank_statements."  /* new */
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
            "score": {
              "score": 9,
              "coverage": 0.9,
              "fieldsPresent": 9,
              "penalties": 0
            },
            "selection": "ran_configs_missing_fingerprints",   /* new */
            "message": "None of the 2 fingerprinted configs in bank_statements passed. Fingerprint Mode is fallback_to_all, so Sensible ran the 1 config without a fingerprint, including this one."  /* new */
          }
        ]
      }
    },
    {
      "documentType": "pay_stubs",
      "configuration": "any_payroll",
      "startPage": 10,
      "endPage": 10,
      "output": {
        "classificationSummary": [
          {
            "configuration": "any_payroll",
            "score": {
              "score": 7,
              "coverage": 1,
              "fieldsPresent": 7,
              "penalties": 0
            },
            "selection": "no_fingerprinted_configs",   /* new */
            "message": "No config in pay_stubs has a fingerprint, so Sensible ran all its configs (1)."  /* new */
          }
        ]
      }
    },
    {
      "documentType": "appraisals",
      "configuration": "form_1004",
      "startPage": 11,
      "endPage": 38,
      "output": {
        "coverage": 0.12,
        "classificationSummary": [
          {
            "configuration": "form_1004",
            "fingerprintMatches": 4,              /* new */
            "fingerprintMatchesFound": 1,         /* new */
            "score": {
              "score": 3,
              "coverage": 0.12,
              "fieldsPresent": 3,
              "penalties": 0
            },
            "selection": "ran_all_configs",       /* new */
            "message": "None of the 2 configs in appraisals passed its fingerprint, and every config has one. Fingerprint Mode is fallback_to_all, so Sensible ran all of them."  /* new */
          },
          {
            "configuration": "form_1073",
            "fingerprintMatches": 4,              /* new */
            "fingerprintMatchesFound": 0,         /* new */
            "score": {
              "score": 1,
              "coverage": 0.05,
              "fieldsPresent": 1,
              "penalties": 0
            },
            "selection": "ran_all_configs",       /* new */
            "message": "None of the 2 configs in appraisals passed its fingerprint, and every config has one. Fingerprint Mode is fallback_to_all, so Sensible ran all of them."  /* new */
          }
        ]
      }
    },
    {
      "documentType": "letters_of_explanation",
      "configuration": "any_letter",
      "startPage": 39,
      "endPage": 39,
      "output": {
        "classificationSummary": [
          {
            "configuration": "any_letter",
            "score": {
              "score": 4,
              "coverage": 1,
              "fieldsPresent": 4,
              "penalties": 0
            },
            "selection": "no_fingerprinted_configs",   /* new */
            "message": "No config in letters_of_explanation has a fingerprint, so Sensible ran all its configs (1)."  /* new */
          }
        ]
      }
    }
  ],
  "errors": []
}
```

### Scenario 2: doc types failing to extract because of strict mode

`appraisals` is strict. `letters_of_explanation` is also strict, by mistake, and its only config has no fingerprint. No fallback type. The bank statements and the pay stub extract exactly as in scenario 1, so they're left out.

```json
{
  "segment_documents_with": "llm",
  "documents": [
    /* bank_statements, pages 0-5 and 6-9, and pay_stubs, page 10: as in scenario 1 */
  ],
  "errors": [
    {
      "documentType": "appraisals",
      "startPage": 11,
      "endPage": 38,
      "reason": "strict_no_fingerprint_match",      /* new */
      "error": "No fingerprints match for this PDF and fingerprint_mode is set to strict"
    },
    {
      "documentType": "letters_of_explanation",
      "startPage": 39,
      "endPage": 39,
      "reason": "strict_no_fingerprinted_configs",  /* new */
      "error": "Document type letters_of_explanation has fingerprint_mode set to strict but no config with a fingerprint, so it can't extract any document; add a fingerprint to a config or set fingerprint_mode to fallback_to_all"  /* new message */
    }
  ]
}
```

Today both items have the first item's message and no `reason` (run `3b7a52df`), so the misconfigured letters type looks like a real mismatch.

### Scenario 3: the same, with a fallback type

The request adds `"fallback_type": "other_documents"`, whose only config, `catch_all`, is LLM-based. The two skipped documents go to the fallback type, and `errors` is empty.

```json
{
  "segment_documents_with": "llm",
  "fallback_type": "other_documents",
  "documents": [
    /* bank_statements, pages 0-5 and 6-9, and pay_stubs, page 10: as in scenario 1 */
    {
      "documentType": "other_documents",
      "configuration": "catch_all",
      "startPage": 11,
      "endPage": 38,
      "fallback": {                                 /* new */
        "reason": "strict_no_fingerprint_match",
        "message": "The LLM assigned pages 11-38 to appraisals, but no config's fingerprint passed and its Fingerprint Mode is strict, so Sensible extracted them with the fallback type other_documents."
      },
      "output": {
        "classificationSummary": [
          {
            "configuration": "catch_all",
            "score": {
              "score": 6,
              "coverage": 1,
              "fieldsPresent": 6,
              "penalties": 0
            },
            "selection": "no_fingerprinted_configs",   /* new */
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
      "fallback": {                                 /* new */
        "reason": "strict_no_fingerprinted_configs",
        "message": "The LLM assigned pages 39-39 to letters_of_explanation, which has Fingerprint Mode strict but no config with a fingerprint, so Sensible extracted them with the fallback type other_documents."
      },
      "output": {
        "classificationSummary": [
          {
            "configuration": "catch_all",
            "score": {
              "score": 3,
              "coverage": 1,
              "fieldsPresent": 3,
              "penalties": 0
            },
            "selection": "no_fingerprinted_configs",   /* new */
            "message": "No config in other_documents has a fingerprint, so Sensible ran all its configs (1)."  /* new */
          }
        ]
      }
    }
  ],
  "errors": []
}
```

Today the same request returns scenario 2's documents and two generic `errors` items, and `other_documents` extracts nothing (run `142f3f70`).

### Standalone, for comparison

The same `bank_statements` doc type, on the credit union statement alone, through `/extract/bank_statements`. Standalone responses use snake_case, and already list skipped configs, without a score; those entries are unchanged.

```json
{
  "type": "bank_statements",
  "configuration": "any_bank",
  "classification_summary": [
    {
      "configuration": "any_bank",
      "score": {
        "value": 9,
        "fields_present": 9,
        "penalties": 0
      },
      "selection": "ran_configs_missing_fingerprints",   /* new */
      "message": "None of the 2 fingerprinted configs in bank_statements passed. Fingerprint Mode is fallback_to_all, so Sensible ran the 1 config without a fingerprint, including this one."  /* new */
    },
    {
      "configuration": "chase",
      "fingerprints": 3
    },
    {
      "configuration": "wells_fargo",
      "fingerprints": 3
    }
  ]
}
```

With `bank_statements` set to strict, the same request still returns HTTP 400 with the plain-text body "No fingerprints match for this PDF and fingerprint_mode is set to strict".

## Open questions for engineering

- **Counts in fingerprint segmentation.** In LLM mode the engine has the counts at filter time and drops them (see change 1). What should `fingerprintMatches` and `fingerprintMatchesFound` mean for a config chosen by portfolio page tests, where each test holds several matches?
- **Message changes.** `strict_no_fingerprinted_configs` gets a new message for a case that today shares the generic strict message. Is that safe for callers that match on message text?
- **Debugging skipped configs.** With skipped configs left out, a customer can't see which ones were tested. Is an opt-in verbose summary worth adding later, for example a request flag that lists every config?
- **Alias on read.** Return `run_configs_missing_fingerprints` when it was written that way, or always the stored canonical value?
