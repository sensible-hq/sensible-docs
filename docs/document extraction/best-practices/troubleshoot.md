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

For an example of identical log entries grouped in the **Errors** tab, see [Advanced: Transform sections data](doc:sections-example-copy-to-section).

## Notes

For more troubleshooting tips, see [Advanced LLM prompt configuration](doc:prompt).
