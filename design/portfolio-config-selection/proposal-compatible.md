# Fingerprints do two jobs: a backward-compatible model

Status: draft for Frances's review, then for engineering. Replaces the renaming approach in [proposal.md](proposal.md), which engineering would reject because it removes `fingerprint_mode`. Every change here is additive, except one change to `fallback_type` behavior, which shipped on 2026-11-16 (sensible-hq/sensible#3523).

## TL;DR

- **The confusion:** fingerprints and LLMs look like rival ways to handle a portfolio, so it's a surprise that fingerprints still matter in an LLM-segmented portfolio.
- **The model:** fingerprints do two separate jobs. Job 1 splits a portfolio into documents, and it's only used when you segment with fingerprints. Job 2 chooses a config within a document type, and it's used everywhere a document type has more than one config, including LLM-segmented portfolios. LLMs and fingerprints never do the same job. In an LLM portfolio, the LLM does job 1 and fingerprints do job 2.
- **The signal:** every extracted document reports which job chose its config, so the mixing is visible in the output, not just in the docs.
- **Compatibility:** `fingerprint_mode` keeps its meaning. It's already the policy for job 2, and only job 2. Its value `fallback_to_all` gets a clearer alias, `run_configs_missing_fingerprints`.

## Why not a separate mode for LLM portfolios

The first idea was to make `fingerprint_mode` apply only to fingerprint segmentation, and add a new mode just for LLM segmentation. It doesn't fit, for three reasons:

- `fingerprint_mode` mostly matters for standalone extractions. In a fingerprint-segmented portfolio it barely acts at all, so restricting it there would take away its main use, which is a breaking change.
- LLM portfolios already follow `fingerprint_mode`, since sensible-hq/sensible#2812 (2025-02) and #3215 (2026-01). Customers who set strict mode for LLM portfolios, like Customer B, rely on it.
- Two settings for the same decision need a rule for which one wins, which brings back the kind of riddle this proposal is meant to remove.

The split that does work is by job, not by segmentation mode. The job split also describes what the engine already does.

## The model

| | Job 1: split a portfolio into documents | Job 2: choose configs within a document type |
| --- | --- | --- |
| Question it answers | Where does each document start and end, and what type is it? | Which of this document type's configs run on this document? |
| Who does it | Fingerprints (portfolio syntax: `first`, `last`, `every`, `any` tests), or the LLM (document type descriptions). Chosen by `segment_documents_with` | Fingerprints (standalone syntax: a config passes at 50% of its matches) |
| When it runs | Portfolios only | Standalone extractions; each document in an LLM-segmented portfolio; pages the fallback type picks up in a fingerprint-segmented portfolio |
| When it doesn't run | Standalone extractions | Documents that fingerprint segmentation found, because job 1 already chose their candidates: the configs whose fingerprints matched, usually one; if several match the same pages, the highest score wins |
| Policy when no fingerprint passes | n/a | `fingerprint_mode`: `run_configs_missing_fingerprints` (alias of `fallback_to_all`) or `strict` |

With the jobs named, the riddles in the current docs become plain statements:

- "Fingerprint Mode is ignored in fingerprint segmentation, except for the fallback type." Job 2 doesn't run on documents that job 1 found with a fingerprint, so there's nothing for Fingerprint Mode to decide. The fallback type's pages are the pages no fingerprint matched, so job 2 runs on them, and Fingerprint Mode applies.
- "Fingerprints matter in LLM mode." The LLM did job 1. Job 2 still needs an answer whenever the document type has more than one config.
- "A config without a fingerprint can't match in fingerprint segmentation, but runs fine in LLM segmentation." Job 1 needs a fingerprint to find pages. Job 2 doesn't.

## Changes for engineering, all additive except the last

1. **Report how each document's config was chosen.** Add a `configSelection` object to each extracted document, with a `by` code and a readable `message`. A document that the fallback type extracted also gets a `fallback` object saying why it went there. See [The new fields in detail](#the-new-fields-in-detail). This is the clear signal: a customer who thinks LLMs and fingerprints don't mix sees `fingerprint_passed` on an LLM-segmented document and knows where to look.
2. **Accept `run_configs_missing_fingerprints` as an alias of `fallback_to_all`.** Writes accept both. Reads keep returning the stored value, so existing readers see no change. The docs and the app lead with the new name.
3. **Add a `reason` field to each `errors` entry**, with the values in [The new fields in detail](#the-new-fields-in-detail). Existing fields, and existing `error` messages, stay as they are.
4. **Report the strict fallback type's skipped pages in `errors`.** Today they're dropped silently (run `4ecee0ff`). This adds data and changes no existing field.
5. **Warn at publish time** when a strict document type has no fingerprinted configs, since it can never extract anything.
6. **Send documents that strict mode skips to the fallback type**, when the request names one. Today they're dropped (run `142f3f70`). This is the one behavior change. It affects only requests that use `fallback_type`, which shipped two weeks before this proposal.

What stays as is: the standalone 400 in strict mode, because changing it would break callers. The docs explain it as job 2's skip in the one request that has nowhere else to report it.

## Mockup: how the docs would read

> **Fingerprints choose configs**
>
> When a document type has more than one config, Sensible uses fingerprints to choose which configs run on each document. This applies to standalone extractions, and to each document in a portfolio, however Sensible segments it. Sensible runs the configs whose fingerprints pass. If none pass, the document type's Fingerprint Mode setting decides:
>
> - `run_configs_missing_fingerprints` (default; also accepted as `fallback_to_all`): Sensible runs the configs that have no fingerprint, or all configs if every config has one.
> - `strict`: Sensible skips the document. In a portfolio, Sensible extracts it using the fallback document type if you name one, and otherwise reports it in `errors`. A standalone extraction fails with a 400 error.
>
> Each extracted document's `configSelection` says how Sensible chose its config, and in which Fingerprint Mode.
>
> **Note:** When fingerprints segment a portfolio, only the configs whose fingerprints find a document run on it, with the highest score winning if more than one matches, so Fingerprint Mode applies only to the pages the fallback document type extracts.

Compared with the current-design mockup in [proposal.md](proposal.md), this one has two exceptions, the standalone 400 and the note, instead of ten.

## Mockup: parameter tables

**Document type settings** (the Fingerprint Mode page, and `DocumentTypeOutput` in `reference/openapi_configuration.json`)

| key | value | description |
| :-- | :---- | :---------- |
| fingerprint_mode | `run_configs_missing_fingerprints`, `fallback_to_all`, `strict`. default: `run_configs_missing_fingerprints` | What Sensible does with a document when the document type has more than one config and none of their fingerprints pass. <br/>For `run_configs_missing_fingerprints`, Sensible runs the configs that have no fingerprint, or all configs if every config has one. `fallback_to_all` is the same setting under its earlier name. <br/>For `strict`, Sensible skips the document. In a portfolio, the fallback document type extracts it if the request names one; otherwise Sensible reports it in `errors`. A standalone extraction fails with a 400 error. <br/>Doesn't apply to documents that fingerprint segmentation finds, because only the configs whose fingerprints matched run on them, and the highest score wins if more than one does. |

**Portfolio extraction request** (`ExtractFromUrlPortfolioRequest`, `GenerateUrlPortfolioRequest`)

| key | value | description |
| :-- | :---- | :---------- |
| fallback_type | string | Extracts the documents that the portfolio's other document types don't: pages that no document type claims, and documents that Sensible skipped because their document type's Fingerprint Mode is `strict` and no fingerprint passed. Generally, give it an LLM-based config. You must also list it in the Types parameter. |

The new fields are in the next section.

## The new fields in detail

**Superseded for the API:** [api-changes.md](api-changes.md) drops `configSelection` and puts the same information in the existing classification summary. The `fallback` and `errors[].reason` tables carry over.

Every value below names the Fingerprint Mode it belongs to, so the mode is visible in the output, not only in the doc type's settings. Messages in `{braces}` are filled in per document. Where a message already exists in the engine, it's kept word for word, because callers may match on it.

### `configSelection`, on each extracted document

Added to each item in a portfolio response's `documents`, and to the standalone response.

| `by` | When | Fingerprint Mode | `message` |
| --- | --- | --- | --- |
| `segmentation_fingerprint` | Fingerprint segmentation found the document with this config's portfolio fingerprint. Job 2 didn't run. | Doesn't apply | "Fingerprint segmentation found pages {start}-{end} with the fingerprint of config {config}." |
| `fingerprint_passed` | Job 2: one or more configs' fingerprints passed, and Sensible ran only those. | Either. Both modes run the configs that pass | "The fingerprints of {configs} passed, so Sensible ran only those configs." |
| `ran_configs_missing_fingerprints` | Job 2: no fingerprint passed, and Sensible ran the configs without fingerprints. | `run_configs_missing_fingerprints` (`fallback_to_all`) | "No config's fingerprint passed. {doc type}'s Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran the configs without fingerprints: {configs}." |
| `ran_all_configs` | Job 2: no fingerprint passed, and every config has a fingerprint, so Sensible ran all of them. | `run_configs_missing_fingerprints` (`fallback_to_all`) | "No config's fingerprint passed, and every config in {doc type} has one. Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran all its configs." |
| `no_fingerprinted_configs` | Job 2: no config in the document type has a fingerprint, so there was nothing to test, and Sensible ran all configs. | `run_configs_missing_fingerprints` (`fallback_to_all`) | "No config in {doc type} has a fingerprint, so Sensible ran all its configs." |

**Why strict mode has no value here.** When strict mode acts, the document type extracts nothing, so there's no extracted document to label. Strict mode appears in the two places where its result does: `fallback.reason`, when the fallback type extracts the skipped document, and `errors[].reason`, when nothing does.

### `fallback`, on documents the fallback type extracted

Added only to documents the request's fallback type extracted. The document's own `configSelection` then describes how the fallback type chose its config, by the fallback type's own Fingerprint Mode.

| `reason` | When | Fingerprint Mode | `message` |
| --- | --- | --- | --- |
| `unclaimed_pages` | No document type claimed the pages: no fingerprint matched them, or the LLM didn't assign them to any other document type. | Doesn't apply | Fingerprint segmentation: "No fingerprint matched pages {start}-{end}, so Sensible extracted them with the fallback type {fallback}." LLM segmentation: "The LLM didn't assign pages {start}-{end} to any other document type, so Sensible extracted them with the fallback type {fallback}." |
| `strict_no_fingerprint_match` | Change 6: the document's type skipped it in strict mode, and the fallback type picked it up. | `strict`, on the document's original type | "The LLM assigned pages {start}-{end} to {doc type}, but no config's fingerprint passed and its Fingerprint Mode is strict, so Sensible extracted them with the fallback type {fallback}." |
| `strict_no_fingerprinted_configs` | Change 6: the document's type is strict and has no fingerprinted configs, so it skipped the document, and the fallback type picked it up. | `strict`, on the document's original type | "The LLM assigned pages {start}-{end} to {doc type}, which has Fingerprint Mode strict but no config with a fingerprint, so Sensible extracted them with the fallback type {fallback}." |

### `errors[].reason`

One new field on each `errors` item (`PortfolioError`). `documentType`, `error`, `startPage`, and `endPage` are unchanged.

| `reason` | When | Fingerprint Mode | `error` message |
| --- | --- | --- | --- |
| `strict_no_fingerprint_match` | LLM segmentation: no config's fingerprint passed for a document, and the request named no fallback type. | `strict` | Unchanged: "No fingerprints match for this PDF and fingerprint_mode is set to strict" |
| `strict_no_fingerprinted_configs` | The document type is strict and has no fingerprinted configs, so it skips every document. Today this case reports the message above, which doesn't say the cause. | `strict` | New: "Document type {doc type} has fingerprint_mode set to strict but no config with a fingerprint, so it can't extract any document; add a fingerprint to a config or set fingerprint_mode to run_configs_missing_fingerprints" |
| `strict_fallback_type_skipped` | Change 4: the fallback type is strict, and none of its configs' fingerprints passed on pages it would have extracted. Today these pages are dropped silently. | `strict`, on the fallback type | New: "Fallback type {fallback} has fingerprint_mode set to strict and no config's fingerprint passed for pages {start}-{end}, so Sensible didn't extract them" |
| `doc_type_has_no_fingerprints` | Fingerprint segmentation: no config in the document type has a fingerprint, so it can't claim any page. Not reported for the fallback type. | Doesn't apply | Unchanged: "Document type has no fingerprints, so it cannot match any page when segmenting documents with fingerprints; add fingerprints or segment documents with LLM" |
| `config_has_no_fingerprints` | Fingerprint segmentation found no documents at all, and this config has no fingerprint. | Doesn't apply | Unchanged: "Configuration {config} has no fingerprints, so it cannot match any page when segmenting documents with fingerprints; add fingerprints or segment documents with LLM" |

The standalone 400 in strict mode keeps its message, "No fingerprints match for this PDF and fingerprint_mode is set to strict". It isn't an `errors` item.

## What the API returns today

Checked on 2026-12-02 against production, docs test account, to make sure none of these fields already exist. The full responses from `GET /documents/{id}` were searched for every key.

| Run | Request | What came back |
| --- | --- | --- |
| `9f7a9ca3` | LLM portfolio, normal mode | Documents with `configuration` and `output.classificationSummary` (the configs that ran, with scores). No field says why those configs ran. `errors: []` |
| `33d07558` | LLM portfolio, strict mode | `errors` items have only `documentType`, `startPage`, `endPage`, `error`. No reason code |
| `3b7a52df` | LLM portfolio, strict doc type with no fingerprinted configs | The same generic message as above, once per document. Nothing says the doc type can never extract |
| `142f3f70` | LLM portfolio, strict, with `fallback_type` | The skipped document is in `errors`; the fallback type extracted nothing |
| `4ecee0ff` | Fingerprint portfolio, strict fallback type | `errors: []`, and the unmatched pages are missing from `documents`: the silent drop |
| `a4dc5deb` | Fingerprint portfolio, normal fallback type | Fallback documents look like any other document. No field says they came from the fallback |
| `191c79b9` | Standalone, normal mode | 200. `configuration` and `classification_summary`, snake_case at the top level. No selection reason |
| (none) | Standalone, strict mode | HTTP 400 with a plain-text body: "No fingerprints match for this PDF and fingerprint_mode is set to strict" |

So `configSelection`, `fallback`, and `errors[].reason` would all be new. On standalone responses the new field would be `config_selection`, to match that response's snake_case.

## Mockup: sample responses

All three use the loan file from the [docs scenario](../../docs/document%20extraction/portfolio.md): a 40-page scanned portfolio, segmented with an LLM. Pages are zero-based, as in the API.

| Pages | Document | Doc type and configs |
| --- | --- | --- |
| 0-5 | Chase checking statement | `bank_statements`: `chase` and `wells_fargo` (layout, fingerprinted), `any_bank` (LLM, no fingerprint) |
| 6-9 | Credit union statement | `bank_statements` |
| 10 | Pay stub | `pay_stubs`: `any_payroll` (LLM, no fingerprint) |
| 11-38 | Narrative appraisal of a mixed-use building | `appraisals`: `form_1004`, `form_1073` (layout, fingerprinted) |
| 39 | Letter of explanation from the borrower | `letters_of_explanation`: `any_letter` (LLM, no fingerprint) |

Existing fields are trimmed to the ones that matter here. New fields are marked `/* new */`.

### Scenario 1: every doc type in normal mode

Everything extracts. The appraisal "succeeds" with both form configs, which is the quiet failure strict mode exists to prevent, and `configSelection` is what makes it visible.

```json
{
  "status": "COMPLETE",
  "segment_documents_with": "llm",
  "documents": [
    {
      "documentType": "bank_statements", "configuration": "chase", "startPage": 0, "endPage": 5,
      "configSelection": { /* new */
        "by": "fingerprint_passed",
        "message": "The fingerprints of chase passed, so Sensible ran only those configs."
      }
    },
    {
      "documentType": "bank_statements", "configuration": "any_bank", "startPage": 6, "endPage": 9,
      "configSelection": { /* new */
        "by": "ran_configs_missing_fingerprints",
        "message": "No config's fingerprint passed. bank_statements's Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran the configs without fingerprints: any_bank."
      }
    },
    {
      "documentType": "pay_stubs", "configuration": "any_payroll", "startPage": 10, "endPage": 10,
      "configSelection": { /* new */
        "by": "no_fingerprinted_configs",
        "message": "No config in pay_stubs has a fingerprint, so Sensible ran all its configs."
      }
    },
    {
      "documentType": "appraisals", "configuration": "form_1004", "startPage": 11, "endPage": 38,
      "output": { "coverage": 0.12 },
      "configSelection": { /* new */
        "by": "ran_all_configs",
        "message": "No config's fingerprint passed, and every config in appraisals has one. Fingerprint Mode is run_configs_missing_fingerprints, so Sensible ran all its configs."
      }
    },
    {
      "documentType": "letters_of_explanation", "configuration": "any_letter", "startPage": 39, "endPage": 39,
      "configSelection": { /* new */
        "by": "no_fingerprinted_configs",
        "message": "No config in letters_of_explanation has a fingerprint, so Sensible ran all its configs."
      }
    }
  ],
  "errors": []
}
```

### Scenario 2: doc types failing to extract because of strict mode

The lender sets `appraisals` to strict, to stop the scenario 1 failure. Someone also set `letters_of_explanation` to strict by mistake; its only config has no fingerprint, so it can never extract. No fallback type. Two documents are missing from `documents`, and `errors` says why, with a different reason for each.

```json
{
  "status": "COMPLETE",
  "segment_documents_with": "llm",
  "documents": [
    { "documentType": "bank_statements", "configuration": "chase", "startPage": 0, "endPage": 5,
      "configSelection": { "by": "fingerprint_passed", "message": "..." } },
    { "documentType": "bank_statements", "configuration": "any_bank", "startPage": 6, "endPage": 9,
      "configSelection": { "by": "ran_configs_missing_fingerprints", "message": "..." } },
    { "documentType": "pay_stubs", "configuration": "any_payroll", "startPage": 10, "endPage": 10,
      "configSelection": { "by": "no_fingerprinted_configs", "message": "..." } }
  ],
  "errors": [
    {
      "documentType": "appraisals",
      "startPage": 11,
      "endPage": 38,
      "reason": "strict_no_fingerprint_match", /* new */
      "error": "No fingerprints match for this PDF and fingerprint_mode is set to strict"
    },
    {
      "documentType": "letters_of_explanation",
      "startPage": 39,
      "endPage": 39,
      "reason": "strict_no_fingerprinted_configs", /* new */
      "error": "Document type letters_of_explanation has fingerprint_mode set to strict but no config with a fingerprint, so it can't extract any document; add a fingerprint to a config or set fingerprint_mode to run_configs_missing_fingerprints"
    }
  ]
}
```

Today, both `errors` items would have the first item's generic message and no `reason` (run `3b7a52df`), so the letters mistake looks the same as a real mismatch.

### Scenario 3: the same, with a fallback type (change 6)

The request adds `"fallback_type": "other_documents"`, whose only config, `catch_all`, is LLM-based. The skipped documents now go to the fallback type, and `errors` is empty. `fallback` says why each one went there. `configSelection` describes the fallback type's own choice.

```json
{
  "status": "COMPLETE",
  "segment_documents_with": "llm",
  "fallback_type": "other_documents",
  "documents": [
    { "documentType": "bank_statements", "configuration": "chase", "startPage": 0, "endPage": 5, "configSelection": { "by": "fingerprint_passed", "message": "..." } },
    { "documentType": "bank_statements", "configuration": "any_bank", "startPage": 6, "endPage": 9, "configSelection": { "by": "ran_configs_missing_fingerprints", "message": "..." } },
    { "documentType": "pay_stubs", "configuration": "any_payroll", "startPage": 10, "endPage": 10, "configSelection": { "by": "no_fingerprinted_configs", "message": "..." } },
    {
      "documentType": "other_documents", "configuration": "catch_all", "startPage": 11, "endPage": 38,
      "fallback": { /* new */
        "reason": "strict_no_fingerprint_match",
        "message": "The LLM assigned pages 11-38 to appraisals, but no config's fingerprint passed and its Fingerprint Mode is strict, so Sensible extracted them with the fallback type other_documents."
      },
      "configSelection": { /* new */
        "by": "no_fingerprinted_configs",
        "message": "No config in other_documents has a fingerprint, so Sensible ran all its configs."
      }
    },
    {
      "documentType": "other_documents", "configuration": "catch_all", "startPage": 39, "endPage": 39,
      "fallback": { /* new */
        "reason": "strict_no_fingerprinted_configs",
        "message": "The LLM assigned pages 39-39 to letters_of_explanation, which has Fingerprint Mode strict but no config with a fingerprint, so Sensible extracted them with the fallback type other_documents."
      },
      "configSelection": { "by": "no_fingerprinted_configs", "message": "..." }
    }
  ],
  "errors": []
}
```

Today, the same request returns scenario 2's documents and two generic `errors` items, and `other_documents` extracts nothing (run `142f3f70`).

The fourth strict reason, `strict_fallback_type_skipped`, only occurs in fingerprint segmentation, so it can't appear in this LLM-segmented file. Its item looks like this:

```json
{ "documentType": "other_documents", "startPage": 0, "endPage": 0,
  "reason": "strict_fallback_type_skipped", /* new */
  "error": "Fallback type other_documents has fingerprint_mode set to strict and no config's fingerprint passed for pages 0-0, so Sensible didn't extract them" }
```

Today that item doesn't exist: the pages are dropped with `errors: []` (run `4ecee0ff`).

## Docs impact

The topic list in [docs-impact.md](docs-impact.md) still applies, with smaller changes: no renames of `fingerprint_mode`, `fallback_type`, or `errors`. The Fingerprint Mode page is rewritten around the two jobs, and `portfolio.md`'s "Fingerprints in LLM mode" section shrinks to a pointer to it. The new and changed fields go into the extraction and configuration specs.

## Open questions for engineering

- **The names and values of `configSelection` and `fallback`.** Can they be computed cheaply from what `classificationSummary` already tracks?
- **Message changes.** `strict_no_fingerprinted_configs` gets a new message for a case that today shares the generic strict message. Is changing it safe for callers that match on message text?
- **Returning the alias.** Should a doc type set with `run_configs_missing_fingerprints` return that value, or `fallback_to_all`? Returning what was written is friendlier, but it means storing the alias.
- **Change 6 and early adopters.** Has anyone used `fallback_type` together with a strict document type in the two weeks since it shipped?
