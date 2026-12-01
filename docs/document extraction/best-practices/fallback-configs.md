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

## Fallback configs in portfolios

If you extract [portfolios](doc:portfolio) in fingerprint mode, a fallback config without a fingerprint can't match any page, so Sensible leaves out the pages that your other configs' fingerprints don't match. To run the fallback config on those pages, name its document type in the extraction request's `fallback_type` parameter. Sensible then extracts the unmatched pages using that document type's configs that have no fingerprints. For an example, see [Fallback example](doc:portfolio#fallback-example).
