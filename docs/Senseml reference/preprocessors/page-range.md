---
title: Page range
excerpt: Limit document extraction to specific pages using startPage and endPage parameters.
deprecated: false
hidden: false
metadata:
  title: ''
  description: Limit document extraction to specific pages using startPage and endPage parameters.
  robots: index
next:
  description: ''
---
Ignores pages outside the specified start page and end page indices. 

**Note**: To configure a page range on a field-by-field basis for LLM-based methods, see each method's Page Range parameter.

## Parameters

| key       | value                      | description                                     |
| --------- | -------------------------- | ----------------------------------------------- |
| type      | `pageRange`                |                                                 |
| startPage | number. default: 0         | Zero-based index of the first page (inclusive).  |
| endPage   | number. default: last page | Zero-based index of the last page (exclusive). `0` is the same as leaving this parameter unspecified. |

**Note**: If the document is already limited to a part of a document, for example by an earlier Page Range preprocessor or because it's one document in a [portfolio](doc:portfolio), then page indices refer to that part. For example, if the range starts on page 2, then `"startPage": 0` is page 2.
