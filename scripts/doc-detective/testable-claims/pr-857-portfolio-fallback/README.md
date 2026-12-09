# Evidence from the 2026-11-30 fallback_type claim tests

The evidence records in this folder (`*.json`; shape: `scripts/doc-detective/schemas/evidence.schema.json`) are the approved claims from `extract-testable-claims` on sensible-hq/sensible-docs#857, which documents sensible-hq/sensible#3523 (`fallback_type`) and sensible-hq/sensible#3524 (portfolio errors). Every run was a portfolio extraction through `generate_upload_url` on production (`https://api.sensible.so/v0`) in the docs test account (`SENSIBLE_TEST_API_KEY`).

- `files/*.request.json`: each run's request body, with the description and config of every doc type it named. `fb_auto_insurance_quotes` and `fb_loss_run_reports` carry the first-and-last-page fingerprints from the Fingerprint example in `portfolio.md`; the account's own `auto_insurance_quotes` and `loss_run_reports` test only the first page, which lets a quote absorb the next unmatched page.
- `files/response_*.json`: the documents, errors, and parsed output from `GET /documents/<id>`.
- `files/*.pdf`: test portfolios built from the pages of `assets/pdfs/portfolio_fallback.pdf` (public docs assets) and a blank page, with `pdfseparate`, `pdfunite`, and Ghostscript. `consecutive.pdf` is pages 1, 3, 2, 4; `blank_gap.pdf` is page 2, a blank page, page 4; `text_gap.pdf` is pages 2, 1, 4.
- `files/catch_all.json`: the LLM config of the fallback doc types, `other_documents` and `w9_forms`.
- `scripts/run_fallback_tests.py`: the script that created the fixtures and made the runs (`python3 -I run_fallback_tests.py <pdf dir> <results.json>`, with `catch_all.json` one directory above the PDFs).
- `claims/`: the claims split from the docs change, and Jev's scores.

The Fallback example's Output section was also re-run (`fb2_interleaved_example`) and matched; it's at priority 2, so `add-doc-tests` turns it into a code test instead of a record here.
