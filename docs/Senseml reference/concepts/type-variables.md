---
title: Type variables
excerpt: 'Define a type once and reuse it across fields, table columns, and queries, so one edit updates every field that formats data the same way.'
deprecated: false
hidden: false
metadata:
  title: ''
  description: 'Define a type once and reuse it across fields, table columns, and queries, so one edit updates every field that formats data the same way.'
  robots: index
next:
  description: ''
---
**Note:** If you're familiar with Sensible, this detailed topic is for you. If you're new to Sensible, see [Types](doc:types).

Define a [type](doc:types) once and refer to it by name in every field that needs it. For example, if 19 fields in a config extract European-format amounts such as `24.000,50`, define the type once, so that a fix to the format is one edit instead of 19.

## Extract amounts with decimal commas

The following example defines a type that formats European-format amounts as numbers, and uses it on 2 table columns and 2 fields. The document writes thousands with periods or spaces and decimals with commas, for example, `24.000,50` and `24 000,50`. The `euAmount` type builds on 2 smaller named types, so each formatting step is also reusable on its own.

**Config**

```json
/* Sensible uses JSON5 to support in-line comments*/
{
  "fields": [
    {
      "type": "typeDefinition", /* names a type; this entry extracts nothing */
      "name": "stripThousands",
      "definition": {
        "id": "replace",
        "pattern": "[ .]", /* remove thousands separators, for example, 24.000,50 becomes 24000,50 */
        "replaceWith": ""
      }
    },
    {
      "type": "typeDefinition",
      "name": "commaDecimal",
      "definition": {
        "id": "replace",
        "pattern": ",(\\d{2})$", /* turn a decimal comma into a period, for example, 24000,50 becomes 24000.50 */
        "replaceWith": ".$1"
      }
    },
    {
      "type": "typeDefinition",
      "name": "euAmount",
      "definition": {
        "id": "compose",
        "types": [
          { "ref": "stripThousands" }, /* a definition can refer to definitions before it */
          { "ref": "commaDecimal" },
          "number"
        ]
      }
    },
    {
      "id": "inventory_1", /* user-friendly ID for extracted target data */
      "anchor": "Inventory 1", /* an anchor is text that always occurs in the same position relative to your target data. Without an anchor, Sensible wouldn't know which page to search in for your target data. */
      "type": "table", /* Sensible formats extracted data as this data type, or returns null if it doesn't recognize extracted data as the specified type */
      "method": {
        "id": "textTable",
        "columns": [
          { "id": "item", "type": "string", "minX": 0.79, "maxX": 1.5 },
          { "id": "count", "type": { "ref": "euAmount" }, "minX": 1.77, "maxX": 2.5 } /* use the named type for a table column, for example, 300.000 becomes 300000 */
        ],
        "stop": { "type": "equals", "text": "Inventory 2" }
      }
    },
    {
      "id": "inventory_2",
      "anchor": "Inventory 2",
      "type": "table",
      "method": {
        "id": "textTable",
        "columns": [
          { "id": "item", "type": "string", "minX": 0.79, "maxX": 1.5 },
          { "id": "count", "type": { "ref": "euAmount" }, "minX": 1.77, "maxX": 2.5 }
        ],
        "stop": { "type": "equals", "text": "Price 1" }
      }
    },
    {
      "id": "new_car_price_1",
      "anchor": { "start": "Price 1", "match": "New Car" },
      "type": { "ref": "euAmount" }, /* use the same named type for a field */
      "method": { "id": "row" } /* target data to extract is distributed on same horizontal line as anchor */
    },
    {
      "id": "new_car_price_2",
      "anchor": { "start": "Price 2", "match": "New Car" },
      "type": { "ref": "euAmount" },
      "method": { "id": "row" }
    }
  ]
}
```

**Example document**\
The following image shows the example document used with this example config:

![Click to enlarge](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/images/final/type_variables.png)

| Example document | [Download link](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/type_variables.pdf) |
| ---------------- | ------------------------------------------------------------------------------------------------------------- |

**Output**

```json
{
  "inventory_1": {
    "columns": [
      {
        "id": "item",
        "values": [
          { "value": "Apples", "type": "string" },
          { "value": "Peaches", "type": "string" },
          "..."
        ]
      },
      {
        "id": "count",
        "values": [
          { "source": "300000", "value": 300000, "type": "number" },
          { "source": "100000", "value": 100000, "type": "number" },
          "..."
        ]
      }
    ]
  },
  "inventory_2": {
    "columns": [
      {
        "id": "item",
        "values": [
          { "value": "Apples", "type": "string" },
          { "value": "Peaches", "type": "string" },
          "..."
        ]
      },
      {
        "id": "count",
        "values": [
          { "source": "300000", "value": 300000, "type": "number" },
          { "source": "100000", "value": 100000, "type": "number" },
          "..."
        ]
      }
    ]
  },
  "new_car_price_1": {
    "source": "24000.50",
    "value": 24000.5,
    "type": "number"
  },
  "new_car_price_2": {
    "source": "24000.50",
    "value": 24000.5,
    "type": "number"
  }
}
```
