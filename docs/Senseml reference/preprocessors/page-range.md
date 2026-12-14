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
Ignores pages outside the start page and end page.

**Note**: To configure a page range on a field-by-field basis for LLM-based methods, see each method's Page Range parameter.

## Parameters

| key       | value                      | description                                     |
| --------- | -------------------------- | ----------------------------------------------- |
| type      | `pageRange`                |                                                 |
| startPage | number. default: 0         | Zero-based index of the first page (inclusive). If the document is already limited to a page range, for example by an earlier Page Range preprocessor or because it's one document in a portfolio, then Sensible counts from the first page of that range. For example, if the range starts on page 2, then `"startPage": 1` is page 3. |
| endPage   | number. default: last page | Zero-based index of the last page (exclusive). Sensible counts it the same way as the Start Page parameter, and stops at the end of an existing page range. `0` is the same as leaving this parameter unset. |

Because Sensible counts from the start of an existing range, a field's page range selects the same pages of a document wherever that document starts in the file.

If a page index isn't a non-negative integer, or the end page isn't greater than the start page, then Sensible ignores the page range and returns a `configuration` error.
