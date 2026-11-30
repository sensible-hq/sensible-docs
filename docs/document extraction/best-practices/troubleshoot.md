---
title: Troubleshooting
excerpt: Learn how to troubleshoot Sensible configs and extractions using API logging,
  text inspection, SenseML linting, and visual query tracing tools.
deprecated: false
hidden: false
metadata:
  title: ''
  description: Learn how to troubleshoot Sensible configs and extractions using API
    logging, text inspection, SenseML linting, and visual query tracing tools.
  robots: index
next:
  description: ''
---
Sensible offers you several ways to troubleshoot your configs and extractions.

## API logging levels

To troubleshoot extractions in API or SDK responses, you can configure verbosity level. For more information, see [verbosity](doc:verbosity).

## Inspect extracted text

Sometimes, the text you see in the rendered document doesn't match the direct-text extraction. To inspect all the text Sensible extracted from a document, use the following config:

```json
{  
  "fields": [
    {
      "id": "all_lines_in_doc",
      "method": {
        "id": "documentRange",
        "includeAnchor": true
      },
      "anchor": {
        "match": {
          "type": "first"
        }
      }
    }
  ]
}
```

## Inspect lines and fields

You can inspect a line to see:

* the extracted text (this text might not match the text in the rendered document)
* dimensions of the line boundaries
* which fields interact with that line:

![Click to enlarge](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/images/final/ui_line_details.png)

## Inspect source text

The Sensible app visually represents SenseML queries in rendered documents using colored symbols. For more information, see [Visual troubleshooting in the SenseML editor](doc:color).

## Lint SenseML

The SenseML pane has a built-in linter for both JSON and the SenseML model. If you see a warning about  invalid JSON, then hover over the red-underlined JSON to see an error message:

![Click to enlarge](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/images/final/ui_linter_SenseML.png)

You can also use the linter to autocomplete parameters.

## Troubleshoot extraction errors

When a field fails, Sensible returns a message in the `errors` array of the extraction response and in the **Errors** tab of the SenseML editor. If the same error repeats, for example, in every section of a section group, Sensible groups the identical errors into one entry and adds a `quantity` field with the number of identical errors. The `errors` array holds up to 20 entries. For more information about the fields in each error, see the `errors` schema in the [extraction API reference](ref:extract-data-from-a-document).

### Example

The following example shows a regular expression typo in a section group that fails in each of the 5 claim sections in an insurance loss run, so Sensible returns one error with `"quantity": 5`.

**Config**

```json
/* Sensible uses JSON5 to support in-line comments*/
{
  "fields": [
    {
      "id": "claims_sections", /* ID for the extracted array of sections */
      "type": "sections", /* extracts repeating sections; returns each section as an object */
      "range": {
        "anchor": { /* required. defines which lines start each section. optionally defines which lines stop each section. optionally scopes the section group */
          "match": { /* required. repeated text marking the start of each section */
            "type": "includes",
            "text": "claim number"
          }
        },
        "stop": { /* optional. text marking each section's bottom boundary; if omitted, each section ends where the next starts */
          "type": "includes",
          "text": "Date of claim",
          "isCaseSensitive": true /* match is case-sensitive */
        }
      },
      "fields": [ /* array of fields to extract from each section. can include computed fields */
        {
          "id": "claim_number",
          "type": "number",
          "anchor": {
            "match": {
              "type": "regex", /* match using a regular expression */
              /* the pattern has a typo: the character class "[" is never closed.
                 Sensible returns a configuration error for this field in
                 each of the 5 claims, and groups the 5 identical errors
                 into one entry with "quantity": 5 */
              "pattern": "^Claim number[:" /* JavaScript-flavored regex. Double-escape special characters, for example, \\s not \s. Doesn't support capturing groups */
            }
          },
          "method": {
            "id": "label",
            "position": "right"
          }
        },
        {
          "id": "_raw_phone_number",
          "type": "phoneNumber",
          "anchor": {
            "match": {
              "type": "includes",
              "text": "Phone number",
              "isCaseSensitive": true
            }
          },
          "method": {
            "id": "row",
            "position": "right"
          }
        },
        /* redact the phone number using Custom Computation method's regex replace operation */
        {
          "id": "redacted_phone_number",
          "method": {
            "id": "customComputation",
            "jsonLogic": {
              "replace": {
                "source": {
                  "var": "_raw_phone_number.value"
                },
                "find_regex": "^.*(\\d{4})$",
                "replace": "***$1"
              }
            }
          }
        }
      ]
    }
  ]
}
```

**Example document**\
The following image shows the example document used with this example config:

![Click to enlarge](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/images/final/copy_to_section.png)

| Example document | [Download link](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/sections.pdf) |
| ---------------- | ------------------------------------------------------------------------------------------------------- |

**Errors**

```json
[
  {
    "field_id": "claims_sections.claim_number",
    "message": "ConfigurationError: Invalid regular expression: /^Claim number[:/: Unterminated character class",
    "type": "configuration",
    "quantity": 5
  }
]
```

## Notes

For more troubleshooting tips, see [Advanced LLM prompt configuration](doc:prompt).
