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

The Fingerprint Mode configuration option applies to scenario 1, not scenario 2.  You can configure this option in the Sensible app in the document type settings tab.

## Standalone files

When a document type has more than one config, fingerprints improve performance. Sensible tests each config's fingerprint for matching text in the document before it runs or skips the config.  

The Fingerprint Mode configuration option determines the strictness of the tests as follows:

| Are fingerprinted configs present in doctype? | Fingerprint test results                                                                                                   | Normal mode                                                                                                                                                            | Strict mode |
| --------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| yes                                           | One or more fingerprinted configs passes.<br/> A config passes if Sensible finds 50% or more of the [matches](doc:fingerprint#fingerprint-scoring) in its fingerprint. | - Run extractions for all fingerprinted configs that pass<br/>- Skip extractions for non-fingerprinted configs if present in document type                             | Same        |
| yes                                           | All fingerprinted configs fail                                                                                             | - If non-fingerprinted configs are present, run all *non*-fingerprinted configs and skip fingerprinted configs<br/>- If all configs are fingerprinted, run all configs | 400 error   |
| no                                            | N/A                                                                                                                        | Run all configs                                                                                                                                                        | 400 error   |

## Extraction scoring

If more than one config runs on a document, you get the extraction from the highest-scoring config. Sensible calculates the score as follows: ` score` = `num of non-null fields` - `penalties for validation errors or warnings`, where penalties are as follows:

* `validation error penalty` = 1 \* `num fields with validation errors`

* `validation warning penalty` = 0.5 \* `num of fields with validation warnings`

## Portfolio files

When Sensible segments a portfolio using fingerprints, it ignores the document type's Fingerprint Mode setting. When an LLM segments a portfolio, Sensible applies the setting to each document in the portfolio. For more information, see [Fingerprints in LLM mode](doc:portfolio#fingerprints-in-llm-mode).

{/* tested claims {"ids": ["fingerprint_segmentation_ignores_mode"]} */}
