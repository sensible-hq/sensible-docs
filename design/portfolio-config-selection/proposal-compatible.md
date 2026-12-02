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
| When it doesn't run | Standalone extractions | Documents that fingerprint segmentation found, because job 1 already chose their config: the config whose fingerprint matched |
| Policy when no fingerprint passes | n/a | `fingerprint_mode`: `run_configs_missing_fingerprints` (alias of `fallback_to_all`) or `strict` |

With the jobs named, the riddles in the current docs become plain statements:

- "Fingerprint Mode is ignored in fingerprint segmentation, except for the fallback type." Job 2 doesn't run on documents that job 1 found with a fingerprint, so there's nothing for Fingerprint Mode to decide. The fallback type's pages are the pages no fingerprint matched, so job 2 runs on them, and Fingerprint Mode applies.
- "Fingerprints matter in LLM mode." The LLM did job 1. Job 2 still needs an answer whenever the document type has more than one config.
- "A config without a fingerprint can't match in fingerprint segmentation, but runs fine in LLM segmentation." Job 1 needs a fingerprint to find pages. Job 2 doesn't.

## Changes for engineering, all additive except the last

1. **Report how each document's config was chosen.** Add a field to each extracted document, for example `configSelectedBy`, with one of these values:
   - `segmentation_fingerprint`: job 1 matched this config's portfolio fingerprint.
   - `fingerprint`: job 2, and this config's fingerprint passed.
   - `missing_fingerprint`: job 2, no fingerprint passed, and Sensible ran the configs without fingerprints.
   - `all_configs`: job 2, no fingerprint passed, and every config has one.
   - `only_config`: the document type has one config, so there was no choice to make.

   This is the clear signal: a customer who thinks LLMs and fingerprints don't mix sees `fingerprint` on an LLM-segmented document and knows where to look.
2. **Accept `run_configs_missing_fingerprints` as an alias of `fallback_to_all`.** Writes accept both. Reads keep returning the stored value, so existing readers see no change. The docs and the app lead with the new name.
3. **Add a `reason` field to each `errors` entry**: `no_fingerprint_match`, `doc_type_has_no_fingerprints`, or `config_has_no_fingerprints`. Existing fields stay.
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
> Each extracted document's `configSelectedBy` field says how Sensible chose its config.
>
> **Note:** When fingerprints segment a portfolio, the fingerprint that finds a document also chooses its config, so Fingerprint Mode applies only to the pages the fallback document type extracts.

Compared with the current-design mockup in [proposal.md](proposal.md), this one has two exceptions, the standalone 400 and the note, instead of ten.

## Mockup: parameter tables

**Document type settings** (the Fingerprint Mode page, and `DocumentTypeOutput` in `reference/openapi_configuration.json`)

| key | value | description |
| :-- | :---- | :---------- |
| fingerprint_mode | `run_configs_missing_fingerprints`, `fallback_to_all`, `strict`. default: `run_configs_missing_fingerprints` | What Sensible does with a document when the document type has more than one config and none of their fingerprints pass. <br/>For `run_configs_missing_fingerprints`, Sensible runs the configs that have no fingerprint, or all configs if every config has one. `fallback_to_all` is the same setting under its earlier name. <br/>For `strict`, Sensible skips the document. In a portfolio, the fallback document type extracts it if the request names one; otherwise Sensible reports it in `errors`. A standalone extraction fails with a 400 error. <br/>Doesn't apply to documents that fingerprint segmentation finds, because the matching fingerprint already chose their config. |

**Portfolio extraction request** (`ExtractFromUrlPortfolioRequest`, `GenerateUrlPortfolioRequest`)

| key | value | description |
| :-- | :---- | :---------- |
| fallback_type | string | Extracts the documents that the portfolio's other document types don't: pages that no document type claims, and documents that Sensible skipped because their document type's Fingerprint Mode is `strict` and no fingerprint passed. Generally, give it an LLM-based config. You must also list it in the Types parameter. |

**Extracted document** (each item in a portfolio response's `documents`, and the standalone response)

| key | value | description |
| :-- | :---- | :---------- |
| configSelectedBy | `segmentation_fingerprint`, `fingerprint`, `missing_fingerprint`, `all_configs`, `only_config` | How Sensible chose the config that extracted this document. For example, `fingerprint` in an LLM-segmented portfolio means the LLM found the document, and a config's fingerprint chose how to extract it. |

**`errors` items** (`PortfolioError`; one new field)

| key | value | description |
| :-- | :---- | :---------- |
| reason | `no_fingerprint_match`, `doc_type_has_no_fingerprints`, `config_has_no_fingerprints` | Why Sensible reported this error. Existing fields `documentType`, `error`, `startPage`, and `endPage` are unchanged. |

## Docs impact

The topic list in [docs-impact.md](docs-impact.md) still applies, with smaller changes: no renames of `fingerprint_mode`, `fallback_type`, or `errors`. The Fingerprint Mode page is rewritten around the two jobs, and `portfolio.md`'s "Fingerprints in LLM mode" section shrinks to a pointer to it. The new and changed fields go into the extraction and configuration specs.

## Open questions for engineering

- **The name and values of `configSelectedBy`.** Is it computed cheaply from what `classificationSummary` already tracks?
- **Returning the alias.** Should a doc type set with `run_configs_missing_fingerprints` return that value, or `fallback_to_all`? Returning what was written is friendlier, but it means storing the alias.
- **Change 6 and early adopters.** Has anyone used `fallback_type` together with a strict document type in the two weeks since it shipped?
