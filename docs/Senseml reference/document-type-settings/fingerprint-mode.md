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
[Fingerprints](doc:fingerprint) test for matching text in a document in two scenarios:

1. determine a document's subtype. When a document type has more than one config, fingerprints improve performance. Sensible tests each config's fingerprint in the document type for matching text in the document before it runs or skips the config. 
2. segment a document's page range in a portfolio file. Sensible tests each config's fingerprint in each specified document type to classify each page by one of the specified document types.
 
Use the Fingerprint Mode parameter to configure whether you allow a document type to contain failing fingerprints or to lack fingerprints.

You can configure this option in the Sensible app in the document type settings tab, where its values are **Standard** and **Strict**. In the API, the values are `fallback_to_all` and `strict`.

## Fingerprint testing

 

Use the Fingerprint Mode configuration option to indicate if a document type must contain successful fingerprints, as follows: 

| Fingerprint test results | Standard (`fallback_to_all`, default) | Strict (`strict`) |
| ------------------------ | ------------------------------------- | ----------------- |
| One or more configs' fingerprints succeed<sup>1</sup>.  | Sensible runs the configs that succeed, and skips the configs without fingerprints. | Same as Standard. |
| No fingerprint succeeds, and some configs have no fingerprint | Sensible runs the configs without fingerprints. | Standalone extraction: 400 error.<br/>LLM-segmented portfolio<sup>2</sup>: Sensible skips the page range that the LLM assigned to the document type, and reports it in the extraction response's `errors` array. |
| No fingerprint succeeds, and every config has a fingerprint | Sensible runs all the configs. | Standalone extraction: 400 error.<br/>LLM-segmented portfolio: Sensible skips the page range that the LLM assigned to the document type, and reports it in the extraction response's `errors` array. |
| No config has a fingerprint | Sensible runs all the configs. | Standalone extraction: 400 error.<br/>LLM-segmented portfolio: Sensible skips the page range that the LLM assigned to the document type, and reports it in the extraction response's `errors` array. |


<sup>1</sup>For more information about success criteria in different scenarios, see the [Fingerprint](doc:fingerprint#fingerprint-scoring) topic.

<sup>2</sup> In a fingerprint-segmented portfolio, Sensible ignores the Fingerprint Mode for all specified document types except for the one specified in the Fallback Type parameter. Sensible .For more information, see [Fingerprint-segmented portfolios](doc:fingerprint-mode#fingerprint-segmented-portfolios).

{/* tested claims {"ids": ["llm_fingerprint_passing_configs_only", "llm_normal_runs_unfingerprinted", "llm_normal_all_fingerprinted_runs_all", "llm_strict_skips_and_reports", "llm_strict_no_fingerprinted_configs"]} */}

## Extraction scoring

If more than one config runs on a document, you get the extraction from the highest-scoring config. Sensible calculates the score as follows: ` score` = `num of non-null fields` - `penalties for validation errors or warnings`, where penalties are as follows:

* `validation error penalty` = 1 \* `num fields with validation errors`

* `validation warning penalty` = 0.5 \* `num of fields with validation warnings`

## Portfolio files

  
### LLM-segmented portfolios

In LLM-segmented portfolio requests, an LLM classifies the page ranges into document types. Then, for extraction, Sensible picks the winning configs in each document type as it does for standalone documents, using the fingerprint testing and extraction scoring described in the preceding sections. 


### Fingerprint-segmented portfolios

In a fingerprint-segmented portfolio, Sensible ignores the Fingerprint Mode for all specified document types except for the one specified in the Fallback Type parameter, for both segmentation and extraction.

Sensible tests every config's fingerprint, in every document type, on every page. Usually one config's fingerprint identifies a page range, and Sensible extracts the pages using that config. In an edge case, more than one config's fingerprint identifies the same page range. The configs can belong to one document type or to several. In that case, Sensible runs all of those configs and chooses the highest-scoring extraction while ignoring the Fingerprint Mode setting.

{/* tested claims {"ids": ["fingerprint_segmentation_ignores_mode"]} */}

### Fallback Type parameter

For all portfolio requests, Sensible runs the Fallback Type parameter on all unclassified page ranges. Then it picks the winning configs as it does for standalone documents. To capture the long tail of unknown document types in unclassified page ranges, Sensible recommends the following for this document type:

- use LLM-based methods in the document type's configs
- don't specify fingerprints in the document type's configs, and ensure the fallback document type's Fingerprint Mode is set to standard
