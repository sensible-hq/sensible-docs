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
Use fallback configs to capture long-tail document variations in a document type. For example, if you have several high-volume providers of a document type, you can capture them with a few dedicated layout-based configs.  Use a generalized LLM-based config to capture the long tail of smaller providers. 

For an example implementation, see [How to capture the long tail when extracting data from paystubs](https://www.sensible.so/blog/paystubs-long-tail).

## Defining fallback document types

If your [portfolios](doc:portfolio) contain unknown document types mixed with known document types, you can define a catch-all fallback document type to discover the unknown types using the `fallback_type` parameter. The fallback runs on pages that your other configs' fingerprints don't match. Generally, make the fallback config an [LLM-based](doc:llm-based-methods) config for maximum flexibility. For an example, see [Fallback example](doc:portfolio#fallback-example).
