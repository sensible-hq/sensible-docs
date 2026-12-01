---
title: Fallback LLM configs
excerpt: Use fallback LLM configs to handle long-tail document variations and capture data from smaller, less common document providers within a document type.
deprecated: false
hidden: false
metadata:
  title: ''
  description: Use fallback LLM configs to handle long-tail document variations and capture data from smaller, less common document providers within a document type.
  robots: index
next:
  description: ''
---
Sensible supports fallbacks at the following levels:

1. **Fields**: In a config, if a field fails to extract data, a fallback field with the same ID extracts the same data using a different method. For more information, see [Fallback fields](doc:fallbacks).
2. **Configs**: In a document type in the default [fingerprint mode](doc:fingerprint-mode), if no config's fingerprint matches a document, Sensible runs the document type's configs that have no fingerprints. Use a generalized LLM-based config as the fallback to capture long-tail document variations. For more information, see the following sections.
3. **Document types**: In a portfolio, if no document type matches some pages, a fallback document type extracts them. For more information, see the following sections.

```mermaid
  flowchart TD
        A([Fallbacks]) --> F["Fallback fields"]
        A --> C["Fallback configs"]
        A --> D["Fallback document types"]

        F --> F1["A field in a config returns null"]
        F1 --> F2["Sensible runs the next field with the same ID"]

        C --> C1["No config's fingerprint matches the document"]
        C1 --> C2["Sensible runs the document type's configs without fingerprints"]

        D --> D1["No document type matches some pages of a portfolio"]
        D1 --> D2["Sensible extracts those pages with the fallback document type"]
```

For other ways to handle variations within a document type, such as conditional execution, see [Handling document variations](doc:document-variations). The following sections cover fallback configs and fallback document types.

## Defining fallback configs

Use fallback configs to capture long-tail document variations in a document type. For example, if you have several high-volume providers of a document type, you can capture them with a few dedicated layout-based configs. Use a generalized LLM-based config to capture the long tail of smaller providers. 

For an example implementation, see [How to capture the long tail when extracting data from paystubs](https://www.sensible.so/blog/paystubs-long-tail).

## Defining fallback document types

If your [portfolios](doc:portfolio) contain unknown document types mixed with known document types, you can define a catch-all fallback document type to discover the unknown types using the `fallback_type` parameter. The fallback runs on pages that your other configs' fingerprints don't match. Generally, make the fallback config an [LLM-based](doc:llm-based-methods) config for maximum flexibility. For an example, see [Fallback example](doc:portfolio#fallback-example).
