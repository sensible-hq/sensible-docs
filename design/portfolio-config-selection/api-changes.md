# API changes: showing how fingerprints chose each config

Status: draft for Frances's review, then for engineering. This is only the API surface of [proposal-compatible.md](proposal-compatible.md), with one change from it: the per-document `configSelection` object is dropped, and its information goes into the existing classification summary instead.

## Summary

| # | Change | Where | Compatibility |
| --- | --- | --- | --- |
| 1 | List every config in the portfolio classification summary, with fingerprint counts, like the standalone summary already does | `documents[].output.classificationSummary` | Additive: new array items and fields |
| 2 | Add `selection` and `message` to each classification summary entry, saying why the config ran or was skipped, and in which Fingerprint Mode | Standalone `classification_summary`, portfolio `classificationSummary` | Additive |
| 3 | Add `reason` to each portfolio `errors` item | `errors[]` | Additive. Two cases get new `error` messages (see the table) |
| 4 | Add `fallback`, with `reason` and `message`, to documents the fallback type extracted | `documents[]` | Additive |
| 5 | Accept `run_configs_missing_fingerprints` as an alias of `fallback_to_all` | Document type `schema.fingerprint_mode` | Additive. Reads return the stored value |
| 6 | Send documents that strict mode skips to the fallback type, when the request names one | Portfolio extraction | Behavior change, limited to requests that use `fallback_type` (shipped 2026-11-16) |
| 7 | Report pages a strict fallback type skips, instead of dropping them silently | `errors[]` | Additive: a new item where today there's none |

Unchanged: the standalone strict-mode 400 and its message. The field names `fingerprint_mode`, `fallback_type`, and `errors`.

## Today's classification summaries

Live runs on 2026-12-02. The doc type has `anyco` (layout, fingerprinted) and `any_insurer` (LLM, no fingerprint).

**Standalone** (`classification_summary`). Every config is listed. A config that ran has a `score`; a skipped config doesn't. `fingerprints_present` is left out when no test passed.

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

## Change 1: portfolio summary parity

Each portfolio summary lists every config in the document's type, as the standalone summary does:

| key | value | description |
| :-- | :---- | :---------- |
| configuration | string | Unchanged. |
| fingerprints | integer | New in portfolios. The number of tests in this config's fingerprint. Absent if the config has no fingerprint. |
| fingerprintsPresent | integer | New in portfolios. The number of those tests that passed. Absent if none passed, matching the standalone field. |
| score | object | Unchanged. Absent if the config didn't run. |

Field names follow each response's existing case: `fingerprints_present` in standalone responses, `fingerprintsPresent` in portfolio responses.

## Change 2: `selection` and `message` on each summary entry

| `selection` | Config ran? | Fingerprint Mode | Applies to | `message` |
| --- | --- | --- | --- | --- |
| `fingerprint_passed` | Yes | Either | Standalone, LLM portfolios, fallback type | "This config's fingerprint passed ({present} of {fingerprints} tests), so Sensible ran it." |
| `fingerprint_failed` | No | Either | Standalone, LLM portfolios, fallback type | "This config's fingerprint didn't pass ({present} of {fingerprints} tests), so Sensible skipped it." |
| `skipped_another_fingerprint_passed` | No | Either | Standalone, LLM portfolios, fallback type | "This config has no fingerprint, and another config's fingerprint passed, so Sensible skipped it." |
| `ran_configs_missing_fingerprints` | Yes | `run_configs_missing_fingerprints` (`fallback_to_all`) | Standalone, LLM portfolios, fallback type | "No config's fingerprint passed. Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran this config, which has no fingerprint." |
| `ran_all_configs` | Yes | `run_configs_missing_fingerprints` (`fallback_to_all`) | Standalone, LLM portfolios, fallback type | "No config's fingerprint passed, and every config in {doc type} has one. Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran all configs, including this one." |
| `no_fingerprinted_configs` | Yes | `run_configs_missing_fingerprints` (`fallback_to_all`) | Standalone, LLM portfolios, fallback type | "No config in {doc type} has a fingerprint, so Sensible ran all its configs." |
| `segmentation_fingerprint` | Yes | Doesn't apply | Fingerprint-segmented portfolios | "Fingerprint segmentation found pages {start}-{end} with this config's fingerprint." |
| `segmentation_no_match` | No | Doesn't apply | Fingerprint-segmented portfolios | "Fingerprint segmentation didn't match this config's fingerprint to pages {start}-{end}." |

**Why strict mode has no value here.** When strict mode acts, the document type extracts nothing, so there's no summary to put it in. Strict mode shows up in `fallback.reason` (change 4) or `errors[].reason` (change 3). In standalone, it's the unchanged 400.

## Change 3: `reason` on portfolio `errors` items

`documentType`, `error`, `startPage`, and `endPage` are unchanged.

| `reason` | When | Fingerprint Mode | `error` message |
| --- | --- | --- | --- |
| `strict_no_fingerprint_match` | LLM segmentation: no config's fingerprint passed for a document, and the request named no fallback type. | `strict` | Unchanged: "No fingerprints match for this PDF and fingerprint_mode is set to strict" |
| `strict_no_fingerprinted_configs` | The document's type is strict and has no fingerprinted configs, so it skips every document. Today this case reports the message above. | `strict` | New: "Document type {doc type} has fingerprint_mode set to strict but no config with a fingerprint, so it can't extract any document; add a fingerprint to a config or set fingerprint_mode to run_configs_missing_fingerprints" |
| `strict_fallback_type_skipped` | Change 7: the fallback type is strict, and none of its configs' fingerprints passed on pages it would have extracted. | `strict`, on the fallback type | New: "Fallback type {fallback} has fingerprint_mode set to strict and no config's fingerprint passed for pages {start}-{end}, so Sensible didn't extract them" |
| `doc_type_has_no_fingerprints` | Fingerprint segmentation: no config in the document type has a fingerprint, so it can't claim any page. Not reported for the fallback type. | Doesn't apply | Unchanged: "Document type has no fingerprints, so it cannot match any page when segmenting documents with fingerprints; add fingerprints or segment documents with LLM" |
| `config_has_no_fingerprints` | Fingerprint segmentation found no documents, and this config has no fingerprint. | Doesn't apply | Unchanged: "Configuration {config} has no fingerprints, so it cannot match any page when segmenting documents with fingerprints; add fingerprints or segment documents with LLM" |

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

All three use the loan file from the docs scenario, segmented with an LLM. Pages are zero-based. Existing fields are trimmed to the ones that matter here. New fields and new array entries are marked `/* new */`. Values such as scores and page ranges are illustrative.

| Pages | Document | Doc type: configs |
| --- | --- | --- |
| 0-5 | Chase statement | `bank_statements`: `chase`, `wells_fargo` (layout, fingerprinted), `any_bank` (LLM, no fingerprint) |
| 6-9 | Credit union statement | `bank_statements` |
| 10 | Pay stub | `pay_stubs`: `any_payroll` (LLM, no fingerprint) |
| 11-38 | Narrative appraisal | `appraisals`: `form_1004`, `form_1073` (layout, fingerprinted) |
| 39 | Borrower's letter | `letters_of_explanation`: `any_letter` (LLM, no fingerprint) |

### Scenario 1: every doc type in normal mode

Everything extracts. The appraisal's summary shows that both form configs failed their fingerprints and ran anyway.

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
            "fingerprints": 3,                    /* new */
            "fingerprintsPresent": 3,             /* new */
            "score": {
              "score": 14,
              "coverage": 1,
              "fieldsPresent": 14,
              "penalties": 0
            },
            "selection": "fingerprint_passed",    /* new */
            "message": "This config's fingerprint passed (3 of 3 tests), so Sensible ran it."  /* new */
          },
          {                                       /* new entry */
            "configuration": "wells_fargo",
            "fingerprints": 3,
            "selection": "fingerprint_failed",
            "message": "This config's fingerprint didn't pass (0 of 3 tests), so Sensible skipped it."
          },
          {                                       /* new entry */
            "configuration": "any_bank",
            "selection": "skipped_another_fingerprint_passed",
            "message": "This config has no fingerprint, and another config's fingerprint passed, so Sensible skipped it."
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
            "message": "No config's fingerprint passed. Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran this config, which has no fingerprint."  /* new */
          },
          {                                       /* new entry */
            "configuration": "chase",
            "fingerprints": 3,
            "selection": "fingerprint_failed",
            "message": "This config's fingerprint didn't pass (0 of 3 tests), so Sensible skipped it."
          },
          {                                       /* new entry */
            "configuration": "wells_fargo",
            "fingerprints": 3,
            "selection": "fingerprint_failed",
            "message": "This config's fingerprint didn't pass (0 of 3 tests), so Sensible skipped it."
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
            "message": "No config in pay_stubs has a fingerprint, so Sensible ran all its configs."  /* new */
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
            "fingerprints": 4,                    /* new */
            "fingerprintsPresent": 1,             /* new */
            "score": {
              "score": 3,
              "coverage": 0.12,
              "fieldsPresent": 3,
              "penalties": 0
            },
            "selection": "ran_all_configs",       /* new */
            "message": "No config's fingerprint passed, and every config in appraisals has one. Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran all configs, including this one."  /* new */
          },
          {
            "configuration": "form_1073",
            "fingerprints": 4,                    /* new */
            "score": {
              "score": 1,
              "coverage": 0.05,
              "fieldsPresent": 1,
              "penalties": 0
            },
            "selection": "ran_all_configs",       /* new */
            "message": "No config's fingerprint passed, and every config in appraisals has one. Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran all configs, including this one."  /* new */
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
            "message": "No config in letters_of_explanation has a fingerprint, so Sensible ran all its configs."  /* new */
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
      "error": "Document type letters_of_explanation has fingerprint_mode set to strict but no config with a fingerprint, so it can't extract any document; add a fingerprint to a config or set fingerprint_mode to run_configs_missing_fingerprints"  /* new message */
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
            "message": "No config in other_documents has a fingerprint, so Sensible ran all its configs."  /* new */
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
            "message": "No config in other_documents has a fingerprint, so Sensible ran all its configs."  /* new */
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

The same `bank_statements` doc type, on the credit union statement alone, through `/extract/bank_statements`. Standalone responses use snake_case.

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
      "message": "No config's fingerprint passed. Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran this config, which has no fingerprint."  /* new */
    },
    {
      "configuration": "chase",
      "fingerprints": 3,
      "selection": "fingerprint_failed",   /* new */
      "message": "This config's fingerprint didn't pass (0 of 3 tests), so Sensible skipped it."  /* new */
    },
    {
      "configuration": "wells_fargo",
      "fingerprints": 3,
      "selection": "fingerprint_failed",   /* new */
      "message": "This config's fingerprint didn't pass (0 of 3 tests), so Sensible skipped it."  /* new */
    }
  ]
}
```

With `bank_statements` set to strict, the same request still returns HTTP 400 with the plain-text body "No fingerprints match for this PDF and fingerprint_mode is set to strict".

## Open questions for engineering

- **Cost of parity.** Do LLM-segmented and fingerprint-segmented portfolios already know each skipped config's fingerprint counts, or would parity need extra work?
- **Message changes.** `strict_no_fingerprinted_configs` gets a new message for a case that today shares the generic strict message. Is that safe for callers that match on message text?
- **Summary size.** Doc types with many configs make every document's summary longer. Is a cap or an opt-in needed?
- **Alias on read.** Return `run_configs_missing_fingerprints` when it was written that way, or always the stored canonical value?
