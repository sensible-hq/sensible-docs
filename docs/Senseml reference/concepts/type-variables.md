---
title: Type variables
excerpt: Define a type once and refer to it by name from many fields, so that changing a shared number or date format takes one edit.
deprecated: false
hidden: false
metadata:
  title: ''
  description: Define a type once and refer to it by name from many fields, so that changing a shared number or date format takes one edit.
  robots: index
next:
  description: ''
---
**Note:** If you're familiar with Sensible, this detailed topic is for you. If you're new to Sensible, see [Types](doc:types).

This topic covers defining a type once and reusing it by name.

## Reuse type variables

When many fields in a config extract data in the same format, you can define the type for that format once and refer to it by name from each field. For example, if 20 fields extract European-formatted amounts such as `24 000,50`, define a [Compose](doc:types#compose) type that parses them, and refer to it from all 20 fields. To change how Sensible parses those amounts, you then edit one definition rather than 20 copies.

To define a type variable, add an entry to the `fields` array with the following parameters:

| key | value | description |
| :-- | :---- | :---------- |
| type (**required**) | `typeDefinition` | |
| name (**required**) | string | The name that fields use to refer to the type. |
| definition (**required**) | [type](doc:types) | The type to reuse, in any form that the Type parameter accepts, for example, `"number"` or a Compose type object. |

To use the type, write `{"ref": "<name>"}` where you'd otherwise write the type. The ref object takes no other parameters. For example, Sensible rejects `{"ref": "euAmount", "roundTo": 2}`. If a field needs a variation of a named type, define a second named type or write the type inline.

## Example

The following example defines a type that parses amounts with spaces between thousands and a comma before the decimals, such as `24 000,50`, and reuses it in two fields. A third field parses amounts with periods between thousands, such as `12.350,00`, using an inline type that reuses part of the first definition.

**Config**

```json
/* Sensible uses JSON5 to support in-line comments*/
{
  "fields": [
    {
      /* define a type that turns a trailing comma decimal into a period decimal, for example, "12350,00" to "12350.00" */
      "type": "typeDefinition",
      "name": "commaDecimal",
      "definition": {
        "id": "replace",
        "pattern": ",(\\d{2})$",
        "replaceWith": ".$1"
      }
    },
    {
      /* define a type for amounts such as "24 000,50". definitions can use other definitions */
      "type": "typeDefinition",
      "name": "euAmount",
      "definition": {
        "id": "compose",
        "types": [
          {
            /* remove the spaces between thousands, for example, "24 000,50" to "24000,50" */
            "id": "replace",
            "pattern": " ",
            "replaceWith": ""
          },
          {
            "ref": "commaDecimal"
          },
          "number"
        ]
      }
    },
    {
      "id": "new_car_price", /* user-friendly ID for extracted target data */
      "anchor": { /* an anchor is text that always occurs in the same position relative to your target data. */
        "start": "Price 2", /* optional. ignore everything before this line */
        "match": "New Car" /* locates the anchor line. accepts a single Match object or an array of Match objects */
      },
      "type": { /* Sensible formats extracted data as this data type, or returns null if it doesn't recognize extracted data as the specified type */
        "ref": "euAmount"
      },
      "method": {
        "id": "row" /* target data to extract is distributed on same horizontal line as anchor */
      }
    },
    {
      "id": "used_car_price",
      "anchor": {
        "start": "Price 2",
        "match": "Used Car"
      },
      "type": {
        /* reuse the same type in a second field */
        "ref": "euAmount"
      },
      "method": {
        "id": "row"
      }
    },
    {
      "id": "used_car_price_dotted",
      "anchor": {
        "start": "Price 1",
        "match": "Used Car"
      },
      "type": {
        /* for amounts such as "12.350,00", write a variation inline and reuse commaDecimal in it */
        "id": "compose",
        "types": [
          {
            /* remove the periods between thousands, for example, "12.350,00" to "12350,00" */
            "id": "replace",
            "pattern": "\\.",
            "replaceWith": ""
          },
          {
            "ref": "commaDecimal"
          },
          "number"
        ]
      },
      "method": {
        "id": "row"
      }
    }
  ]
}
```

**Example document**\
The following image shows the example document used with this example config:

![Click to enlarge](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/images/final/type_variables.png)

| Example document | [Download link](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/type_variables.pdf) |
| ---------------- | ------------------------------------------------------------------------------------------------------------------ |

**Output**

```json
{
  "new_car_price": {
    "source": "24000.50",
    "value": 24000.5,
    "type": "number"
  },
  "used_car_price": {
    "source": "12350.00",
    "value": 12350,
    "type": "number"
  },
  "used_car_price_dotted": {
    "source": "12350.00",
    "value": 12350,
    "type": "number"
  }
}
```
