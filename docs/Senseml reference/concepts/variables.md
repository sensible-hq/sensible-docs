---
title: Variables
excerpt: >-
  Define an anchor or a type once and refer to it by name in many fields, so a
  config stays short and one edit updates every field that uses it.
deprecated: false
hidden: false
metadata:
  title: ''
  description: >-
    Define an anchor or a type once and refer to it by name in many fields, so a
    config stays short and one edit updates every field that uses it.
  robots: index
next:
  description: ''
---
**Note:** If you're familiar with Sensible, this detailed topic is for you. If you're new to Sensible, see [Anchor](doc:anchor) and [Types](doc:types).

Define an anchor or a type once, and refer to it by name in every field that needs it. For example, if 19 fields in a config round a currency to the third decimal place, define a `roundedTo3` type once, so that a fix to the format is one edit instead of 19.

## Define and refer to variables

To define a variable, add a field with a name and the anchor or type it stands for. The field extracts nothing. You can add it to any `"fields"` array, including in sections and in the branches of the [Conditional](doc:conditional) method. You can also define type variables in the [Add Computed Fields](doc:add-computed-fields) method.

To use a variable, write `{"ref": "<name>"}` anywhere SenseML accepts an anchor or a type, including inside another variable's definition, so you can build a variable from smaller ones.

{/* tested claims {"ids": ["var_definition_no_output", "var_define_in_branch", "var_ref_anywhere"]} */}

## Anchor variables

You can reuse anchors by defining them with `"type": "anchorDefinition"` and then referring to them as variables. For example, reuse a complex anchor for concise syntax:

```json
/* Sensible uses JSON5 to support in-line comments*/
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
    },
```

You can define named anchors in conditional extraction and refer to them in subsequent fields:

```json
{
  "fields": [
    {
      /* is the form in English or Spanish? */
      "id": "language",
      "anchor": "Customer language spoken: ",
      "method": {
        "id": "row",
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

{/* tested claims {"ids": ["var_branch_visible_after", "var_branch_redefine"]} */}

For more information, see [Conditional execution](doc:conditional).

## Type variables

You can reuse types by defining them with `"type": "typeDefinition"` and then referring to them as variables. For example, reuse a currency type that rounds to 3 decimal places:

```json
{
  "fields": [
    {
      "type": "typeDefinition", /* names a type for later reuse; this field extracts nothing */
      "name": "roundedTo3",
      "definition": {
        "id": "currency",
        "roundTo": 3 /* for example, $1,234.5678 becomes 1234.568 */
      }
    },
    {
      "id": "unit_price",
      "anchor": "unit price",
      "type": { "ref": "roundedTo3" }, /* use the roundedTo3 type defined in the previous field */
      "method": { "id": "row" }
    }
  ]
}
```
