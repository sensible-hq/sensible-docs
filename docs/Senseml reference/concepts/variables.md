---
title: Variables
excerpt: Define an anchor or a type once and refer to it by name from many fields, for simpler, shorter configs.
deprecated: false
hidden: false
metadata:
  title: ''
  description: Define an anchor or a type once and refer to it by name from many fields, for simpler, shorter configs.
  robots: index
next:
  description: ''
---
**Note:** If you're familiar with Sensible, this detailed topic is for you. If you're new to Sensible, see [Anchor](doc:anchor) and [Types](doc:types).

Define an anchor or a type once, and then refer to it by name, for simpler, shorter syntax. Instead of repeating the same anchor or type in every field that uses it, you write it once as a variable and refer to it with a short ref, `{"ref": "<name>"}`. Your config is shorter and easier to read, and changing the anchor or type takes one edit.

## Anchor variables

When several fields share a complex anchor, define the anchor once and refer to it from each field, rather than repeating the full Anchor object in every field.

To define an anchor variable, add an entry to the `fields` array with the following parameters:

| key | value | description |
| :-- | :---- | :---------- |
| type (**required**) | `anchorDefinition` | |
| name (**required**) | string | The name that fields use to refer to the anchor. |
| anchor (**required**) | [Anchor object](doc:anchor) | The anchor to reuse. |

To use the anchor, write `{"anchor": {"ref": "<name>"}}` in a field.

### Anchor variable examples

The following example defines a complex anchor once and reuses it in two fields:

```json
{
  "fields": [
    {
      /* declare the named anchor variable for later reuse */
      "type": "anchorDefinition",
      "name": "liability_workers_comp",
      "anchor": {
        "start":{"text":"Certificate of liability insurance","type":"equals"},
        "match":{"text":"workers compensation","type":"equals"},
        "end":{"type":"equals","text":"the acord name and logo are registered marks of acord"}
      }
    },
    {
      /* extract text from a box 1.15" to the right of the named anchor  */
      "id": "subrogation_waived",
      "method": {
        "id": "box",
        "offsetX": 1.15,
        "position": "right"
      },
      "anchor": {
        "ref": "liability_workers_comp"
      }
    },
    {
      /* extract text from a box 0.07" to the left of the named anchor  */
      "id": "insurer_letter",
      "method": {
        "id": "box",
        "offsetX": -0.07,
        "position": "left"
      },
      "anchor": {
        "ref": "liability_workers_comp"
      }
    }
  ]
}
```

The following example defines the same named anchor differently in each branch of a conditional field, so one field extracts the customer ID from forms in English or Spanish:

```json
{
  "fields": [
    {
      /* is the form in English or Spanish? */
      "id": "language",
      "anchor": "Customer language spoken: ",
      "method": {
        "id": "label",
        "position": "right"
      }
    },
    {
      /* if the form is in English ...  */  
      "method": {"id": "conditional",
      "condition": {"==": [{"var": "language.value"}, "english"]},
      "fieldsOnPass": [
    {
      /* declare the named anchor in English  */
      "type": "anchorDefinition",
      "name": "customer_id_anchor",
      "anchor": "customer ID number"
    },
    ], "fieldsOnFail": [{
      /* otherwise declare it in Spanish */  
      "type": "anchorDefinition",
      "name": "customer_id_anchor",
      "anchor": "identificación del cliente"
    }]}},
    {
      "id": "customer_id",
      "anchor": {
        /* use the named anchor to extract the customer ID in either language  */
        "ref": "customer_id_anchor"
      },
      "method": {
        "id": "label",
        "position": "right"
      }
    }
  ]
}
```

For more information, see [Conditional execution](doc:conditional).

### Where an anchor variable is available

- **Order matters.** A field can use an anchor variable only if the definition comes before the field in the same `fields` array.
- **Conditional fields share definitions with the fields around them.** A definition in the Fields On Pass or Fields On Fail parameter of a [Conditional](doc:conditional) method is available to the fields after the conditional field, as the preceding example shows.
- **Sections don't see definitions from outside the section.** To use an anchor variable in [sections](doc:sections), define it in the section's `fields` array.
- **Definitions don't cross configs.** Each config starts with no anchor variables.

{/* tested claims {"ids": ["av_definition_before_field", "av_sections_scope"]} */}

### Anchor variable errors

Sensible returns a `configuration` error, and null for the field, for a ref to an undefined name and for anchor definitions that refer to each other in a cycle. For example:

```json
{
  "field_id": "customer_id",
  "message": "ConfigurationError: Undefined named anchor customer_id_anchr",
  "type": "configuration"
}
```

Sensible checks a ref when a field uses it, so it doesn't report a bad ref when you save the config, or in a field that it skips.

{/* tested claims {"ids": ["av_undefined_ref", "av_circular_definitions"]} */}

## Type variables

When many fields extract data in the same format, define the type once and refer to it from each field, rather than repeating the full type in every field. For example, if 20 fields extract European-formatted amounts such as `24 000,50`, define a [Compose](doc:types#compose) type that parses them once, rather than writing the same Compose type 20 times.

To define a type variable, add an entry to the `fields` array with the following parameters:

| key | value | description |
| :-- | :---- | :---------- |
| type (**required**) | `typeDefinition` | |
| name (**required**) | string | The name that fields use to refer to the type. |
| definition (**required**) | [type](doc:types) | The type to reuse, in any form that the Type parameter accepts, for example, `"number"` or a Compose type object. |

To use the type, write `{"ref": "<name>"}` where you'd otherwise write the type. The ref object takes no other parameters. For example, Sensible doesn't publish a config that contains `{"ref": "euAmount", "roundTo": 2}`. If a field needs a variation of a named type, define a second named type or write the type inline.

You can use a ref in the following places:

- the Type parameter of a field or a [computed field](doc:computed-field-methods#parameters)
- the Type parameter of a table column, a [List](doc:list) method property, or a [Query Group](doc:query-group) query
- the [Type Filters](doc:method#parameters) parameter
- inside a [Compose](doc:types#compose) or [Any](doc:types#any) type
- inside another type definition

{/* tested claims {"ids": ["tv_ref_takes_no_other_parameters", "tv_ref_positions_match_inline_types"]} */}

### Type variable example

The following example defines a type that parses amounts with spaces between thousands and a comma before the decimals, such as `24 000,50`, and reuses it in two fields. A third field parses amounts with periods between thousands, such as `12.350,00`, using an inline type that reuses part of the first definition.

{/* code test {"testId": "extract_type_variables", "description": "Run the example config on the example document and check the documented output"} */}

**Config**

{/* inline config */}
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

{/* inline document */}

| Example document | [Download link](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/type_variables.pdf) |
| ---------------- | ------------------------------------------------------------------------------------------------------------------ |

**Output**

{/* inline output */}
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
{/* code test end */}

### Where a type variable is available

- **Order matters.** A field can use a type variable only if the definition comes before the field in the same `fields` array. A definition can use definitions that come after it, as long as all of them come before the field that uses it.
- **Conditional fields share definitions with the fields around them.** A definition in the Fields On Pass or Fields On Fail parameter of a [Conditional](doc:conditional) method is available to the fields after the conditional field. So you can define the same name differently in each branch.
- **Sections don't see definitions from outside the section.** To use a type variable in [sections](doc:sections), define it in the section's `fields` array.
- **The Add Computed Fields method doesn't see definitions from outside it.** To use a type variable in the [Add Computed Fields](doc:add-computed-fields) method, define it in that method's `fields` array.
- **Definitions don't cross configs.** Each config starts with no type variables.

{/* tested claims {"ids": ["tv_definition_before_field", "tv_definition_uses_later_definition", "tv_conditional_branch_definitions", "tv_sections_scope"]} */}

### Type variable errors

Sensible returns a `configuration` error, and null for the field, for a ref to an undefined name, for type definitions that refer to each other in a cycle, and for a type that takes more than 1,000 ref lookups to resolve. For example:

```json
{
  "field_id": "new_car_price",
  "message": "ConfigurationError: Undefined named type euAmout",
  "type": "configuration"
}
```

Sensible checks a ref when a field uses it, so it doesn't report a bad ref when you save the config, or in a field that it skips. The following cases differ:

- In a [Query Group](doc:query-group) method, all the fields in the query group return null.
- In [cell rows](doc:cell-rows), a computed field returns null in each row. If you list the field in the Required Fields parameter, Sensible drops every row and reports no error.

{/* tested claims {"ids": ["tv_undefined_ref", "tv_circular_definitions"]} */}
