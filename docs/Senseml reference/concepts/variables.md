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

## Define and refer to variables

To define a variable, add a field with a name and the anchor or type it stands for. The field extracts nothing. You can add it to any `"fields"` array, including in sections and in the branches of the [Conditional](doc:conditional) method. You can also define type variables in the [Add Computed Fields](doc:add-computed-fields) method.

To use a variable, write `{"ref": "<name>"}` anywhere SenseML accepts an anchor or a type, including inside another variable's definition, so you can build a variable from smaller ones.

### Where a variable is visible

* **Order matters.** A field can use a variable only if the definition comes before the field in the same `"fields"` array. A definition can refer to definitions after it, as long as all of them come before the field that uses it.
* **Conditional branches share definitions with the fields around them.** A definition in the Fields On Pass or Fields On Fail parameter of the Conditional method is visible to the fields after the conditional. So you can define the same name differently in each branch, for example, to match an anchor in English in one branch and in Spanish in the other.
* **Sections don't see definitions from outside.** In [sections](doc:sections), fields see only the definitions inside the section's `"fields"` array. To use a variable in a section, define it inside the section.
* **The Add Computed Fields method doesn't see type definitions from outside.** Define the type inside the method's `"fields"` array.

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

## Type variables

You can reuse types by defining them with `"type": "typeDefinition"` and then referring to them as variables. For example, reuse a number type that rounds to 2 decimal places:

```json
{
  "fields": [
    {
      "type": "typeDefinition", /* names a type for later reuse; this field extracts nothing */
      "name": "roundedAmount",
      "definition": {
        "id": "number",
        "roundTo": 2 /* for example, 1,234.567 becomes 1234.57 */
      }
    },
    {
      "id": "total", /* user-friendly ID for extracted target data */
      "anchor": "total", /* an anchor is text that always occurs in the same position relative to your target data. Without an anchor, Sensible wouldn't know which page to search in for your target data. */
      "type": { "ref": "roundedAmount" }, /* Sensible formats extracted data as this data type, or returns null if it doesn't recognize extracted data as the specified type */
      "method": {
        "id": "row" /* target data to extract is distributed on same horizontal line as anchor */
      }
    }
  ]
}
```
