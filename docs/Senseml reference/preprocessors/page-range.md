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
| endPage   | number. default: last page | Zero-based index of the last page (exclusive). Sensible counts it the same way as the Start Page parameter, and stops at the end of an existing page range even if this page is later. `0` is the same as leaving this parameter unset. |

If a page index isn't a non-negative integer, or the end page isn't greater than the start page, then Sensible ignores the page range and returns a `configuration` error.

# Examples

The following example shows extracting data from the first and last pages of a bank statement that's bundled in one file with a tax return and a paystub.

**Config**

```json
/* Sensible uses JSON5 to support in-line comments*/
{
  "preprocessors": [
    {
      "type": "pageRange",
      /* keep the bank statement on pages 2-6, and ignore the tax return on pages 0-1 and the paystub on page 7 */
      "startPage": 2,
      "endPage": 7
    }
  ],
  "fields": [
    {
      "method": {
        "id": "queryGroup",
        "pageRange": {
          /* counts from the start of the bank statement, so page 0 is the document's page 2 */
          "startPage": 0,
          "endPage": 1
        },
        "queries": [
          {
            "id": "account_holder", /* user-friendly ID for extracted target data */
            "description": "name of the account holder",
            "type": "string"
          },
          {
            "id": "statement_date",
            "description": "statement date",
            "type": "date"
          }
        ]
      }
    },
    {
      "method": {
        "id": "queryGroup",
        "pageRange": {
          /* the bank statement's last page, which is the document's page 6.
             with no end page, the range stops at the end of the bank statement, so it excludes the paystub */
          "startPage": 4
        },
        "queries": [
          {
            "id": "fee_period",
            "description": "monthly service fee period",
            "type": "string"
          },
          {
            "id": "monthly_service_fee",
            "description": "standard monthly service fee",
            "type": "currency" /* Sensible formats extracted data as this data type, or returns null if it doesn't recognize extracted data as the specified type */
          }
        ]
      }
    }
  ]
}
```

**Example document**

| Example document | [Download link](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio_bank_paystub_tax.pdf) |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------- |

**Output**

```json
{
  "account_holder": {
    "value": "Dominic Bogdan",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "statement_date": {
    "source": "August 11, 2021",
    "value": "2021-08-11T00:00:00.000Z",
    "type": "date",
    "confidenceSignal": "confident_answer"
  },
  "fee_period": {
    "value": "07/14/2021 - 08/11/2021",
    "type": "string",
    "confidenceSignal": "confident_answer"
  },
  "monthly_service_fee": {
    "source": "$7.00",
    "value": 7,
    "unit": "$",
    "type": "currency",
    "confidenceSignal": "confident_answer"
  }
}
```
