---
title: Fallbacks
excerpt: >-
  Extract data that your main fields, configs, or document types miss, using a
  backup at the field, config, or portfolio level.
deprecated: false
hidden: false
metadata:
  title: ''
  description: >-
    Extract data that your main fields, configs, or document types miss, using a
    backup at the field, config, or portfolio level.
  robots: index
next:
  description: ''
---
Sensible supports fallbacks at the following levels:

1. **Fields**: In a config, if a field fails to extract data, a fallback field with the same ID extracts the same data using a different method.
2. **Configs**: In a document type, use deterministic configs for higher-volume layouts, and capture the long tail of document variations with a fallback LLM-based config.
3. **Portfolios**: In portfolio files that contain known and unknown document types, extract information from the unknown document types using a fallback LLM-based document type.

```mermaid
  flowchart TD
        A([Fallbacks]) --> F["Fields"]
        A --> C["Configs"]
        A --> D["Portfolios"]

        F --> F1["A field in a config returns null"]
        F1 --> F2["Sensible runs the next field with the same ID"]

        C --> C1["A document type's dedicated configs don't fit a document"]
        C1 --> C2["A fallback LLM-based config captures the long-tail variation"]

        D --> D1["A portfolio contains unknown document types"]
        D1 --> D2["A fallback document type containing LLM-based configs extracts them"]
```

For other ways to handle variations within a document type, such as conditional execution, see [Handling document variations](doc:document-variations).

## Handle field variations with fallback fields

Use fallback fields to handle [document variations](doc:document-variations) in a document type. If a field fails to extract data, you can specify a backup, or fallback field to extract the same data using a different method. To specify fallbacks between fields, specify consecutive fields that use the same ID. 

Fallbacks enable you to use a single config to extract data from similar documents whose formatting can vary. For example, say you want to extract a "total amount" field that appears in a table in document revision A and in a free-text paragraph in document revision B. You can define two fields in one configuration with the same ID (`total_amount`), which use the Row method and the Query Group method, respectively. 

A field evaluates as "failed" and falls back if it returns an empty array, null, or undefined. A field evaluates to "passed" and doesn't fall back if it returns an empty string or 0. Fallback fields can be of any kind. For example, you can fall back from a field, to a computed field, to a section group.

**Limitations:**

* Fallbacks don't work across nested objects. For example, you can't fall back from a parent section group's field to a child section group's field. Fallbacks work across nested [conditional](doc:conditional) execution statements.
* Fallbacks don't work in a Query Group method. To specify fallback fields, define each one in a separate query group.

### Example 1

If a company's explanation of benefits lists the patient's name near the phrase "received for" in other cases and near the phrase "claimant" in others, you can write fallbacks like the following:

```json
{
  "fields": [
    {
      /* first look for patient name in a region to the right of the phrase "received for" */
      "id": "patient_name",
      "anchor": "received for",
      "method": {
        "id": "region",
        "start": "right",
        "offsetX": 0,
        "offsetY": -0.1,
        "width": 2.5,
        "height": 0.3
      }
    },
    /* if that fails, look for it in a row near the phrase "claimant" */
    {
      "id": "patient_name",
      "anchor": "claimant",
      "method": {
        "id": "row",
        "position": "right"
      }
    },
  ]
}
```

### Example 2: LLM prompt fallbacks

Sometimes a field works for most documents in a document type, but returns null or an inaccurate response (a "false positive") for a few documents. This situation is most common with LLM-based methods. Rather than rewrite the LLM prompt, which can cause regressions, create fallbacks targeted at the failing documents. 

LLM-based field fallbacks differ from other field fallbacks, because the failing field can return a non-null false positive. To force a failing field to return null, add an anchor to the field. The field returns `null` if the text isn't present in the document. 

For example, you parse automotive repair invoices. For most auto shops' invoices, the prompt `total parts price` extracts a total price. For Andy & Son's car shop's invoices, this prompt returns `null` or it returns an inaccurate response, for example, a subtotal.  Through experimenting, you find a successful prompt:  `What is the 'total parts price'. The total parts price will be labeled 'total parts' or something semantically similar. It's not a value that can be summed from the line items on the invoice.` To create a fallback field for Andy & Son's shop, create two fields with the same ID:

```json
{
  "fields": [
    /*
       use fallbacks to create a detailed prompt for 
       Andy & Son's invoices and more general prompt
       for all other invoices
       fallback fields in query groups must be defined in
       separate groups, so define two single-member groups
     */
      
    {
      /* if Sensible doesn't find the anchor text 
          "Andy & Son's" in the invoice,
           it returns null for the parts_total_price field in this group
           and falls back to the parts_total_price in the next group.
           Use the anchor to avoid non-null false positives.
           */
      "anchor": "Andy & Son's",
      "method": {
        "id": "queryGroup",
        "searchBySummarization": "page",
        "queries": [
          {
            "id": "parts_total_price",
            "description": "What is the 'total parts price'. The total parts price will be labeled 'total parts' or something semantically similar.  It's not a value that can be summed from the line items on the invoice",
            "type": "string"
          }
        ]
      }
    },
    {
      "method": {
        "id": "queryGroup",
        "searchBySummarization": "page",
        "queries": [
          {
            /* this field runs only if the previous
            parts_total_price field returns null */
            "id": "parts_total_price",
            "description": "total parts price",
            "type": "string"
          }
        ]
      }
    }
  ]
}
```

Fallback fields can be of any kind. For example, you can fallback from an LLM-based field to a layout-based field, or from a computed field to a section group. For more information, see [Field query object](doc:field-query-object).

## Capture long-tail documents with fallback configs

Use fallback configs to capture long-tail document variations in a document type. For example, if you have several high-volume providers of a document type, you can capture them with a few dedicated layout-based configs. Use a generalized LLM-based config to capture the long tail of smaller providers.

For an example implementation, see [How to capture the long tail when extracting data from paystubs](https://www.sensible.so/blog/paystubs-long-tail).

## Extract unknown documents in portfolios with fallback document types

If your [portfolios](doc:portfolio) contain unknown document types mixed with known document types, you can use the Fallback Type parameter to define a catch-all fallback document type that extracts from the unknown types using an [LLM-based](doc:llm-based-methods) config. For more information, see [Fallback document type for unidentified document segments in a portfolio](doc:portfolio#fallback-document-type-for-unidentified-document-segments-in-a-portfolio).