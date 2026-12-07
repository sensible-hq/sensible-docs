---
title: Fingerprint mode
excerpt: Control whether Sensible extracts a document that no config's fingerprint matches.
deprecated: false
hidden: false
metadata:
  title: ''
  description: Control whether Sensible extracts a document that no config's fingerprint matches.
  robots: index
next:
  description: ''
---
[Fingerprints](doc:fingerprint) test for matching text in a document to determine:

1. the document's subtype, for standalone files and for each document in a portfolio that an LLM segments
2. the document's page range in multi-document, or "portfolio", files.

The Fingerprint Mode configuration option applies to both scenarios. You can configure this option in the Sensible app in the document type settings tab, where its values are **Standard** and **Strict**. In the API, the values are `fallback_to_all` and `strict`.

## Standalone files

When a document type has more than one config, fingerprints improve performance. Sensible tests each config's fingerprint for matching text in the document before it runs or skips the config.  

The Fingerprint Mode configuration option determines the strictness of the tests as follows:

| Are fingerprinted configs present in doctype? | Fingerprint test results                                                                                                   | Standard (`fallback_to_all`)                                                                                                                                           | Strict (`strict`) |
| --------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| yes                                           | One or more fingerprinted configs passes.<br/> A config passes if Sensible finds 50% or more of the [matches](doc:fingerprint#fingerprint-scoring) in its fingerprint. | - Run extractions for all fingerprinted configs that pass<br/>- Skip extractions for non-fingerprinted configs if present in document type                             | Same        |
| yes                                           | All fingerprinted configs fail                                                                                             | - If non-fingerprinted configs are present, run all *non*-fingerprinted configs and skip fingerprinted configs<br/>- If all configs are fingerprinted, run all configs | 400 error   |
| no                                            | No config has a fingerprint                                                                                                                        | Run all configs                                                                                                                                                        | 400 error   |

## Extraction scoring

If more than one config runs on a document, you get the extraction from the highest-scoring config. Sensible calculates the score as follows: ` score` = `num of non-null fields` - `penalties for validation errors or warnings`, where penalties are as follows:

* `validation error penalty` = 1 \* `num fields with validation errors`

* `validation warning penalty` = 0.5 \* `num of fields with validation warnings`

## Portfolio files

### Fingerprint-segmented portfolios

If you segment portfolios using fingerprints, Fingerprint Mode matters only for your fallback document type. Only the configs whose fingerprints find a document run on it: usually one config, or, if more than one config's fingerprint matches the same pages, all of them, and Sensible keeps the highest-scoring extraction. So the setting has nothing to decide for those documents. For the fallback document type, it applies on the pages that no fingerprint matches. In Standard mode, the fallback document type runs its configs without fingerprints, or all its configs if every one has a fingerprint. In Strict mode, it extracts nothing, and Sensible doesn't report those pages. For more information about fallback document types, see [Multi-document extractions](doc:portfolio#fallback-document-type-for-unidentified-document-segments-in-a-portfolio).

{/* tested claims {"ids": ["fingerprint_segmentation_ignores_mode"]} */}

### LLM-segmented portfolios

A mortgage lender receives each loan file as one scanned portfolio: bank statements, appraisals, pay stubs, and letters from the borrower, in no fixed order. Pay stubs and letters share no text that fingerprints could match, so the lender segments the file with an LLM. Within the `bank_statements` document type, though, the lender writes a layout-based config with a fingerprint for each high-volume bank, and an LLM-based config without a fingerprint for every other bank. In an LLM-segmented portfolio, Sensible uses fingerprints to choose the config for each document. After the LLM segments the portfolio and assigns each document a document type, Sensible tests the document using the fingerprints in that document type's configs, as it does for a standalone document. The document type's Fingerprint Mode setting, Standard (`fallback_to_all`) or Strict (`strict`), determines which configs run:

| Fingerprint test results | Standard (`fallback_to_all`, default) | Strict (`strict`) |
| ------------------------ | --------------------------- | -------- |
| One or more configs' fingerprints pass | Sensible runs the configs that pass, and skips the configs without fingerprints. | Same as Standard. |
| No fingerprint passes, and some configs have no fingerprint | Sensible runs the configs without fingerprints. | Sensible skips the document, and reports its document type and page range in the extraction response's `errors` array. |
| No fingerprint passes, and every config has a fingerprint | Sensible runs all the configs. | Sensible skips the document and reports it in `errors`. |
| No config has a fingerprint | Sensible runs all the configs. | Sensible skips every document of the document type and reports each one in `errors`. |

Sensible doesn't extract a document that strict mode skips using the fallback document type.

In the loan file, Standard mode suits `bank_statements`: a credit union's statement passes no fingerprint, so the LLM-based config extracts it. Strict mode suits an `appraisals` document type whose only configs are layout-based configs for standard appraisal forms. Sensible skips an appraisal in another format and reports it in `errors`, rather than extracting it using a config written for a different form. For an example, see [Fingerprint Mode with LLM segmentation](doc:portfolio#fingerprint-mode-with-llm-segmentation).

{/* tested claims {"ids": ["llm_fingerprint_passing_configs_only", "llm_normal_runs_unfingerprinted", "llm_normal_all_fingerprinted_runs_all", "llm_strict_skips_and_reports", "llm_strict_no_fingerprinted_configs", "llm_strict_skip_not_fallback"]} */}
