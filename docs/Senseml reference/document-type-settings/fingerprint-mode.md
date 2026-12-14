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
 
Use the Fingerprint Mode parameter to configure whether you want to be warned when a document type contains failing fingerprints or no fingerprints.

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

<sup>2</sup> In a fingerprint-segmented portfolio, Sensible ignores the Fingerprint Mode for all specified document types except for the one specified in the Fallback Type parameter. For more information, see [Fingerprint-segmented portfolios](doc:fingerprint-mode#fingerprint-segmented-portfolios).

{/* tested claims {"ids": ["llm_fingerprint_passing_configs_only", "llm_normal_runs_unfingerprinted", "llm_normal_all_fingerprinted_runs_all", "llm_strict_skips_and_reports", "llm_strict_no_fingerprinted_configs"]} */}

## Extraction scoring

If more than one config runs on a document, you get the extraction from the highest-scoring config. Sensible calculates the score as follows: ` score` = `num of non-null fields` - `penalties for validation errors or warnings`, where penalties are as follows:

* `validation error penalty` = 1 \* `num of failed validations with error severity`

* `validation warning penalty` = 0.5 \* `num of failed validations with warning severity`

A field that fails more than one validation adds a penalty for each validation it fails.

## Portfolio files

  
### LLM-segmented portfolios

In LLM-segmented portfolio requests, an LLM classifies the page ranges into document types. Then, for extraction, Sensible picks the winning configs in each document type as it does for standalone documents, using the fingerprint testing and extraction scoring described in the preceding sections. 


### Fingerprint-segmented portfolios

In a fingerprint-segmented portfolio, Sensible ignores the Fingerprint Mode for all specified document types except for the one specified in the Fallback Type parameter, for both segmentation and extraction.

Sensible tests every config's fingerprint, in every document type, on every page. Usually one config's fingerprint identifies a page range, and Sensible extracts the pages using that config. In an edge case, more than one config's fingerprint identifies the same page range. The configs can belong to one document type or to several. In that case, Sensible runs all of those configs and chooses the highest-scoring extraction while ignoring the Fingerprint Mode setting.

{/* tested claims {"ids": ["fingerprint_segmentation_ignores_mode"]} */}

### Fallback Type parameter

To extract the pages in a portfolio that none of your document types recognize, you can name a fallback document type in the Fallback Type parameter. For both segmentation methods, Sensible extracts each unclassified page range using that document type. Sensible doesn't test the fallback document type's fingerprints on an unclassified page range. Instead, it runs the document type's configs that have no fingerprint, or all of its configs if every config has a fingerprint, and returns the highest-scoring extraction. If the fallback document type's Fingerprint Mode is Strict, Sensible extracts no unclassified page ranges, and doesn't report them in the `errors` array.

In an LLM-segmented portfolio, the LLM can also assign a page range to the fallback document type. That page range isn't unclassified, so Sensible picks the configs as described in [LLM-segmented portfolios](doc:fingerprint-mode#llm-segmented-portfolios).

To capture the long tail of unknown document types in unclassified page ranges, Sensible recommends the following for the fallback document type:

- use LLM-based methods in the document type's configs
- don't specify fingerprints in the document type's configs, and set the document type's Fingerprint Mode to Standard
