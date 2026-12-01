# Evidence from the 2026-11-30 batch API claim tests

For every call as a curl command with its response, see [TRANSCRIPT.md](TRANSCRIPT.md).

The evidence records in this folder (`*.json`; shape: `scripts/doc-detective/schemas/evidence.schema.json`) are the approved, checked form of these tests. This README is the narrative behind them. `build_records.py` writes the records from the requests and responses in `files/`.

Everything ran on **production** (`https://api.sensible.so/v0`) on 2026-11-30, after sensible-hq/sensible#3521 merged. The API runs used the **docs test account** (`SENSIBLE_TEST_API_KEY`). The example ran in **Frances's account** (`SENSIBLE_API_KEY`), because only that account has all three out-of-the-box document types the example needs.

A create-batch call takes no document, so the API runs' records cite the request body as both the config and the document. Link to a run in the Sensible app: `https://app.sensible.so/extraction?e=<id>`.

## Claim: a batch needs Doc Type or Portfolio Doc Types, and only one

| run | request | status | response |
| --- | --- | --- | --- |
| `neither` (test) | `documentNames` only | 400 | `Missing document type` |
| `both` (test) | `docType` and `portfolioDocTypes` | 400 | `Specified document type does not exist` |
| `doctype_only` (control) | `docType: "1040s"` | 200 | batch `b28c32ca-81be-4463-987b-532b0e1ab480` |
| `portfolio_only` (control) | `portfolioDocTypes: ["1040s"]` | 200 | batch `626199a0-6607-48d5-bb56-3305284f008b` |

Result: holds, with a bug. The `both` message is misleading: `1040s` exists, and the real problem is sending both parameters. Code: `src/api/extract/batch.ts`, where a portfolio batch with `docType` or `configuration` returns `INVALID_DOCUMENT_TYPE_RESPONSE`, and a batch with neither returns `MISSING_DOCUMENT_TYPE`.

## Claim: Segment Documents With requires Portfolio Doc Types

| run | request | status | response |
| --- | --- | --- | --- |
| `segment_with_doctype` (test) | `docType` with `segmentDocumentsWith: "llm"` | 400 | `body must have property portfolioDocTypes when property segmentDocumentsWith is present` |
| `segment_with_portfolio` (control) | `portfolioDocTypes` with `segmentDocumentsWith: "llm"` | 200 | batch `822132d9-f020-450d-88b8-ade566c3a407` |

Result: holds. The error message names the missing parameter, so the page states the requirement without describing the 400. Code: the body schema's `dependencies` in `src/api/extract/batch.ts`, added by sensible-hq/sensible#3521.

## Claim: the example produces the Output block

The page's example request created batch `fbdab6c5-7e17-480a-b2c2-52c207f27df2`. Uploading `assets/pdfs/portfolio_bank_paystub_tax.pdf` to its upload URL produced extraction [`cce2533d-dcde-42d6-b71d-18a411aed35a`](https://app.sensible.so/extraction?e=cce2533d-dcde-42d6-b71d-18a411aed35a), segmented with LLMs:

| documentType | configuration | startPage | endPage |
| --- | --- | --- | --- |
| `1040s` | `1040_2019` | 0 | 1 |
| `bank_statements` | `wells_fargo_checking` | 2 | 6 |
| `pay_stubs` | `gusto` | 7 | 7 |

Result: holds; the page's Output block shows these ranges. The 8-page PDF ends at `endPage` 7, so the ranges are zero-based. The saved response leaves out `actor` (the API key name) and `download_url` (a signed URL). `files/batch_example.sh` reruns the whole flow, including the upload URL call, which takes `GET`.
