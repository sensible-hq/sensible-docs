---
title: Variables
excerpt: 'Define an anchor or a type once and refer to it by name in many fields, so a config stays short and one edit updates every field that uses it.'
deprecated: false
hidden: false
metadata:
  title: ''
  description: 'Define an anchor or a type once and refer to it by name in many fields, so a config stays short and one edit updates every field that uses it.'
  robots: index
next:
  description: ''
---
**Note:** If you're familiar with Sensible, this detailed topic is for you. If you're new to Sensible, see [Anchor](doc:anchor) and [Types](doc:types).

Define an anchor or a type once, and refer to it by name in every field that needs it. For example, if 19 fields in a config extract European-format amounts such as `24.000,50`, define the type once, so that a fix to the format is one edit instead of 19.

## Anchor variables

You can reuse anchors by defining them and then referring to them as variables. For example, reuse a complex anchor for concise syntax:

```json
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

## Type variables

Like anchor variables, type variables let you define a [type](doc:types) once and reuse it.

To name a type, add a field with `"type": "typeDefinition"`, a name, and the type's definition. The field extracts nothing. You can add it to any `"fields"` array, including in sections, in the branches of the [Conditional](doc:conditional) method, and in the [Add Computed Fields](doc:add-computed-fields) method. You can't define a type inside another type, such as in a Compose type's `"types"` array.

To use the type, write `{"ref": "<name>"}` where you'd otherwise write the type:

```json
{
  "fields": [
    {
      "type": "typeDefinition",
      "name": "roundedAmount",
      "definition": { "id": "number", "roundTo": 2 }
    },
    {
      "id": "total",
      "anchor": "total",
      "type": { "ref": "roundedAmount" },
      "method": { "id": "row" }
    }
  ]
}
```

You can use a reference anywhere SenseML accepts a type:

* a field's Type parameter, including computed fields
* a table column's Type parameter
* a property's type in the [List](doc:list) method
* a query's Type parameter in the [Query Group](doc:query-group) method
* the [Type Filters](doc:method#parameters) parameter
* inside a [Compose](doc:types#compose) or [Any](doc:types#any) type
* inside another type definition, so you can build a type from smaller named types

A reference can't take other parameters. For example, Sensible won't save or publish a config that contains `{"ref": "roundedAmount", "roundTo": 0}`. To vary a named type for one field, define a second named type, or write the type inline.

### Where a type variable is visible

Type variables follow the same rules as anchor variables:

* **Order matters.** A field can use a named type only if the definition comes before the field in the same `"fields"` array. A definition can refer to definitions after it, as long as all of them come before the field that uses it.
* **Conditional branches share definitions with the fields around them.** A definition in the Fields On Pass or Fields On Fail parameter of the [Conditional](doc:conditional) method is visible to the fields after the conditional. So you can define the same name differently in each branch, for example, to format amounts differently for documents in English and in Spanish.
* **Sections don't see definitions from outside.** In [sections](doc:sections), fields see only the definitions inside the section's `"fields"` array. To use a type in a section, define it inside the section.
* **The [Add Computed Fields](doc:add-computed-fields) method doesn't see definitions from outside.** Define the type inside the method's `"fields"` array.
* **Definitions don't cross configs.** Each config starts with no type variables.

### Errors

If a field refers to a name that isn't defined, or if definitions refer to each other in a cycle, Sensible returns null for the field and adds a configuration error to the extraction's errors. For example, a field that misspells `roundedAmount` as `roundedAmont` returns `ConfigurationError: Undefined named type roundedAmont`, and 2 definitions that refer to each other return `ConfigurationError: Circular named type a -> b -> a`. For methods that extract several fields at once, such as the Query Group method, the error applies to every field the method extracts.

Sensible doesn't check names when you save a config. It checks a reference only when it extracts the field that uses it, so a field that Sensible skips, for example, in a conditional branch that doesn't run, reports no error.
