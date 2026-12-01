# Docs tests

Tests that run inside a docs page and check the page still tells the truth. There are two kinds:

- **UI tests** walk through the Sensible app the way the page tells a reader to, for example signing in and opening the Document Types tab. [Doc Detective](https://docs.doc-detective.com) runs them.
- **Code tests** check a page's claims against the Sensible API, for example, a documented SenseML config's output, how fingerprints segment a portfolio, hidden test fixtures that back up a doc assertion, or which files Sensible classifies. `code_tests.py` runs them.

Both are written as MDX comments in the page, `{/* ... */}`, so the rendered page doesn't show them.

**Write markup as MDX comments.** ReadMe's editor saves a page's HTML comments (`<!-- ... -->`) as MDX comments, so MDX is the form that survives an edit there. The runner and Doc Detective read both forms, so older pages written with HTML comments still run.

**Keep markup short.** The rendered page hides it, but it's still in the page's HTML, where agents and anything else that reads the source can see it. Write short test IDs and descriptions, name content types by extension (`"as": "xlsx"`), and leave out optional keys such as `label` unless a report needs them. [`TEST-MATRIX.md`](TEST-MATRIX.md) lists every test, the claim it checks, how often CI runs it, and its last saved result.

## How it works

The tests are evidence that a page was true when someone tested it. Sensible's API and SenseML rarely change behavior, so most of a test's value is the record of that run: a saved report, the commit it tested, and the fixtures it used. CI reruns the tests on a schedule, and a failure is your cue to check the page, the fixture, or the product.

```mermaid
flowchart LR
    page["Docs page<br/>test markup in MDX comments"] --> runsh["run.sh"]
    runsh --> dd["Doc Detective<br/>UI tests"]
    runsh --> ct["code_tests.py<br/>code tests"]
    ct --> api["Sensible API<br/>docs test account"]
    dd --> results["output/<br/>UI results and code-test records"]
    ct --> results
    results --> report["report.html"]
    report --> scrub["scrub and leak check"]
    scrub -->|DOC_TESTS_SAVE_REPORT=1| saved["reports/<br/>saved report and results"]
    saved --> matrix["TEST-MATRIX.md"]
    pages["test-pages.json<br/>priority per page"] --> plan["plan_runs.py"] --> ci["doc-tests.yml<br/>one job per page"] --> runsh
```

### The pieces

| Piece | What it does |
| --- | --- |
| Test markup | Comments in the page, each a single line in the form `{/* name {json} */}`. Code tests use markers that say where each part comes from: `inline` (shown on the page), `fixture` (committed, private), or `expect` (written in the test). The shape follows Doc Detective's inline tests, so a later move to Doc Detective stays possible. |
| `codetests/markup.py` | Reads a page's tests and checks the markup rules before anything calls Sensible. |
| `codetests/kinds/` | One module per kind of claim: documented output, portfolio documents, fingerprint, and classification. Each kind parses its markup, runs its claim, and writes its part of the record and of each report. |
| `codetests/runner.py` | Runs each code test through its kind, and records what happened, including a crash. |
| `codetests/sensible.py` | Calls the Sensible API with the docs test account: extractions, classification, sample doc types, and fixtures. |
| Records | One JSON file per code test in `output/code-tests/`, checked against `schemas/record.schema.json` plus the kind's section in `schemas/kinds/`. A record names its kind. Reports read records, never the API. |
| Results | One result per test, whatever ran it (`codetests/results.py`, `schemas/result.schema.json`): the UI tests' Doc Detective results, the code tests' records, and other runners' results in `output/results/`. The report, the CI summary, the failure issue, the saved results, and the matrix all read results, so a test's status means the same everywhere. A marked-up test with no result is "not run", which fails the page. |
| `codetests/reports/` | The HTML report, the text summary, the CI summary, and the failure and envelope issues. |
| `run.sh` | Runs one page end to end: UI tests, code tests, report, scrub, leak check, and, if you ask, save. |
| `test-pages.json`, `plan_runs.py`, `.github/workflows/doc-tests.yml` | CI: each tested page has a priority, the planner picks the pages for each run, and the workflow runs each page as its own job. |
| `test_matrix.py` | Writes `TEST-MATRIX.md` and the saved results in `reports/`. |
| Evidence records | One JSON file per record-only claim in `testable-claims/pr-<number>-<feature>/`, grouped by the docs PR that tested it, checked against `schemas/evidence.schema.json` by `codetests/evidence.py` (see [Record-only claims](#record-only-claims)). Nothing runs them. |

### What happens in a run

1. `run.sh` clears `output/` and runs Doc Detective, if the page has UI tests.
2. `code_tests.py` checks each code test's markup, then runs it on the docs test account. For a fixture, it first restores the doc type and config in the account to match the committed files.
3. The runner compares what Sensible returned with what the page claims, and writes a record.
4. `report.py` builds `output/report.html` from the Doc Detective results and the records. The header shows the commit the run tested.
5. `scrub.sh` removes secret values from every output file, and `check_secrets.py` fails the run if any remain.
6. With `DOC_TESTS_SAVE_REPORT=1`, `run.sh` saves the results and the report to `reports/` and regenerates `TEST-MATRIX.md`.

### What persists, and what doesn't

Keep what can't be rebuilt from the repo, and delete what can.

| Thing | Where | Lifetime |
| --- | --- | --- |
| Fixture doc types and configs (`fixture_*`) | Docs test account, with the committed files in `scripts/doc-detective/fixtures/<group>/` | Persist. Each run restores them to the committed files first, and warns about anything it changed. |
| Sample doc types (`docs_ci_sample_<page>__<testId>…`): each output test's config, and fingerprint and portfolio samples | Docs test account | Persist between runs, so the report's editor links open what ran. Each run of a test replaces them from the page; orphans are deleted. |
| Fixture files (test documents, reference documents) | In the fixture's own folder, `scripts/doc-detective/fixtures/<group>/`. A fixture that uses a docs PDF names it in place (`docs_pdf`) instead of copying it, so there's one copy, in `assets/pdfs/`. | Committed. |
| Saved report and results | `reports/<page>.html` and `.json` | Persist until the next saved run of the page. |
| Raw run output | `output/` | Overwritten on every run; git-ignored. |
| Evidence records, and the configs, documents, and responses they cite | `testable-claims/pr-<number>-<feature>/` and `testable-claims/pr-<number>-<feature>/files/` | Committed. Replaced only by a new approved record. |

### Extending it

| To add | You change | Notes |
| --- | --- | --- |
| A test to a tested page | The page's markup | Regenerate `TEST-MATRIX.md`. |
| A tested page | The page's markup, and an entry in `test-pages.json` with a priority | CI fails if a page has tests but no entry. |
| A fixture | A folder under `fixtures/` with its doc type, config, `manifest.json`, and files | Pages refer to it by doc type name; the folder's location is free. |
| A kind of claim (for example, an API status code) | A module in `codetests/kinds/`, its record section's schema in `schemas/kinds/`, one line in `kinds.KINDS`, and unit tests. If it calls an endpoint the client doesn't yet, `sensible.py` too. | `codetests/kinds/__init__.py` lists what a kind module defines; `classification.py` is the shortest to copy. `tests/test_kinds.py` registers a made-up kind to check that nothing else needs to change. |
| A record-only claim | A `tested claims` comment in the claim's section, and an evidence record with its files in `testable-claims/pr-<number>-<feature>/` | Records are written only after the `extract-testable-claims` review step approves them. Regenerate `TEST-MATRIX.md`. |
| A kind of test runner (for example, the parameter-table checks or the API contract tests) | Its own code, a step in `run.sh` before `report.py html` that writes `output/results/<runner>.json` (a list of results; see `schemas/result.schema.json`) | Its results then appear in report.html, the CI summary, the failure issue, the saved results, and the matrix, and a failure fails the run. Its tests aren't in the page's markup, so each result carries its own test ID, kind, claim, and evidence links. |

## Run the tests

1. Install the dependencies once:

   ```bash
   npm install --global doc-detective@4.38.1
   pip install --target scripts/doc-detective/.deps -r scripts/doc-detective/requirements.txt
   ```

   `.doc-detective.json` turns off two Doc Detective defaults: **`autoUpdate`** (it would otherwise download and run a newer version from npm on startup, so only the pinned version runs) and **`telemetry`** (it would otherwise send anonymous usage data, versions and pass/fail counts, to PostHog). Doc Detective is AGPL-3.0; it's used only as an unmodified, separately run test tool, not distributed or hosted.

2. Put the keys in `.env` at the repo root (it's git-ignored):

   ```
   SENSIBLE_TEST_EMAIL=...       # the docs test account
   SENSIBLE_TEST_PASSWORD=...
   SENSIBLE_TEST_API_KEY=...     # the docs test account's API key
   ANTHROPIC_API_KEY=...         # for the LLM judge; ANTHROPIC_KEY also works
   SENSIBLE_DEV_API_KEY=...      # optional: the dev account's key, for features not in production yet
   ```

   **Code tests against dev.** `DOC_TESTS_ENV=dev` runs code tests on Sensible's dev API (`https://api.sensible.so/dev`) with `SENSIBLE_DEV_API_KEY`, for features that aren't in production yet. It never falls back to the production key. The default, `prod`, uses `https://api.sensible.so/v0` and `SENSIBLE_TEST_API_KEY`. Fixtures live per account: create them in dev for pre-release tests, then re-create them in production when the docs publish.

3. Run a page:

   ```bash
   scripts/doc-detective/run.sh "docs/document extraction/getting-started.md"
   ```

   It runs the UI tests, checks every UI test and step actually ran, runs the code tests, writes `scripts/doc-detective/output/report.html`, scrubs secret values from every report file, then checks that none are left (`check_secrets.py`). It exits 1 if anything failed, including a leak.

   To keep the evidence in the repo, run with `DOC_TESTS_SAVE_REPORT=1` when a page's docs are final. After a clean leak check, `run.sh` saves two files under `scripts/doc-detective/reports/`, named for the page path (for example `docs-senseml-reference-concepts-file-types`):
   - `<name>.html`: the scrubbed report;
   - `<name>.json`: each test's result, the commit it tested, whether the page or the test tooling had uncommitted changes, when it ran (UTC), and the Sensible environment.

   It then regenerates `TEST-MATRIX.md`. Commit all three; they stay as they are until the next saved run. The report's header shows the same commit and time. `output/` is git-ignored and overwritten on every run. CI never saves: its runs check that claims still hold, and open issues when they don't.

   For what else persists between runs, see [What persists, and what doesn't](#what-persists-and-what-doesnt).

Other commands:

| Command | What it does |
| --- | --- |
| `code_tests.py --file PAGE --check-syntax` | Checks the markup and code blocks. No keys or network. |
| `code_tests.py --file PAGE --list` | Lists the page's tests. |
| `code_tests.py --file PAGE --check-fixtures` | Reports fixtures that differ from the test account, without changing anything. |
| `code_tests.py --file PAGE --test ID` | Runs one code test. |
| `code_tests.py --file PAGE --probe-blank [--test ID]` | Finds examples that don't read their document. Runs each code test that names a document on a blank page instead (one extraction each), compares the output with the inline output, and prints JSON to stdout: `[{"testId": ..., "unchanged": true or false, "detail": "..."}]`. `unchanged: true` means the blank page gave the documented output, so the example can drop its document. A test the probe couldn't run reports `unchanged: false` and an `error` with its failure category. LLM values are compared exactly, without the judge. Skips fixture, portfolio, and fingerprint tests. Exits 0 when it ran, whatever the results, and 2 when it can't run (no key, or the blank page doesn't resolve). |
| `code_tests.py --file PAGE --build-envelope 10` | Builds each code test's regression baseline from 10 runs. |
| `code_tests.py --file PAGE --extend-envelope 10` | Adds 10 runs to each saved baseline. |
| `python3 -m unittest discover -s scripts/doc-detective/tests -t scripts/doc-detective` | Runs the offline tests of this tooling. No keys or network. |

## Markup

### UI tests

Doc Detective's own syntax. Each step is one action, with a `description` the report shows:

```markdown
{/* test {"testId": "app_document_types_page", "description": "Sign in with the test account, then open the Document Types tab"} */}
{/* step {"description": "Log into account: open the sign-in page", "goTo": {"url": "https://app.sensible.so/signin/"}} */}
{/* step {"description": "Log into account: enter the email", "type": {"keys": "$SENSIBLE_TEST_EMAIL", "selector": "input[name=\"email\"]"}} */}
{/* test end */}
```

`$NAME` takes a value from the environment. Doc Detective's automatic step detection is off (`.doc-detective.json`), so only these comments run.

### Code tests

Markers inside a code test say where each part comes from: **`inline`** parts are published on the page (what readers see and copy), a **`fixture`** is private and committed (a doc type, its SenseML config, and a reference document in the test account), and **`expect`** is an expectation written in the test itself, for claims the page makes in prose or a table. "Config" always means a SenseML config; a test's own JSON is its **options**.

````markdown
{/* code test {"testId": "extract_auto_insurance_anyco", "description": "Run the tutorial config against the example document and check the documented output"} */}

   {/* inline document */}

   | Example document | [Download link](https://raw.githubusercontent.com/.../auto_insurance_anyco.pdf) |

{/* inline config */}
```json
{ "fields": [ ... ] }
```

{/* inline output */}
```json
{ "policy_number": { ... } }
```
{/* code test end */}
````

| Marker | Points at |
| --- | --- |
| `{/* inline document */}` | The first link on the next line: the page's own download link, so there's one copy of the URL. |
| `{/* inline document {"from": "ID"} */}` | Another code test's document, for a section without its own link. |
| No `{/* inline document */}` | The example doesn't read a document, for example a constant field and JsonLogic on it, so the page shows none. The test runs on a blank one-page PDF, `assets/pdfs/blank_page.pdf` (`BLANK_DOCUMENT_URL` in `codetests/settings.py`, its raw URL on `v0`), and the report says so. Only a test that compares an inline output can leave the document out: fixture, portfolio, and fingerprint tests need one, and another test can't reuse the blank page with `"from"`. |
| `{/* inline config */}` | The next code block: the config, uploaded exactly as written, comments included. |
| `{/* inline config {"fragment": "field"} */}` | The next code block is a one-field excerpt (`{ ... },`). It runs wrapped in `{"fields": [ ... ]}`. |
| `{/* inline output */}` | The next code block: the output the page claims. For a config with a postprocessor, it can show the postprocessor's output as a top-level `"postprocessorOutput"` key (see [What a code test checks](#what-a-code-test-checks)). |

### Fingerprint claims (portfolio segments)

For a claim about how fingerprints segment a portfolio, a code test runs a private **fixture** instead of a code block on the page, and checks an **expect** written in the test, comparing the extraction's documents (configs and page ranges) instead of `parsed_document`:

```markdown
{/* code test {"testId": "last_test_fails", "description": "...", "segment_documents_with": "fingerprints"} */}
{/* inline document */}
| Example document | [Download link](https://raw.githubusercontent.com/.../portfolio_bank_paystub_tax.pdf) |
{/* fixture {"name": "fixture_fp_demo_last_fails"} */}
{/* expect {"compare": "documents", "documents": [["fixture_last_fails", 1, 8]]} */}
{/* code test end */}
```

| Marker or option | Meaning |
| --- | --- |
| `code test {"segment_documents_with": "fingerprints"}` | A portfolio extraction, segmented with fingerprints. Named after the public API's parameter, which it sets. Without it, a code test runs a single-document extraction. |
| `{/* fixture {"name": "<doc type name>"} */}` | A fixture: the doc type with that name in the test account, as committed in a folder under `scripts/doc-detective/fixtures/` (`<name>.doctype.json`, `<name>.<config>.config.json`, a `manifest.json` listing its reference documents, and the fixture's own files). The name is exactly what the app shows; the runner finds its folder. Repeatable: each fixture is its own doc type, and all are requested together. Doc type, config, and reference document names must start with `fixture_`, so nobody deletes them in the app by accident. Fixture doc types are persistent: the runner creates or republishes them (to production) when they're missing or differ, and never deletes them. |
| `{/* expect {"compare": "documents", "documents": [...]} */}` | The documents the page claims, as `[config, firstPage, lastPage]` with **printed (1-based)** page numbers, to match the prose. `[]` means no documents. |
| `code test {"fallback_type": "<doc type>"}` | The portfolio's fallback document type, sent as the public API's `fallback_type`: one of the test's fixtures, or an inline config's `doc_type`. |

These comparisons are exact: fingerprinting uses no LLM, so there's no judge and no envelope. A mismatch fails as `SEGMENTS_DRIFT`.

**Fixtures and samples together:** a test can run the page's own config beside fixture doc types the page doesn't show, for example a fallback config whose fingerprinted siblings live in another example. Give the sample's `inline config` a `doc_type` and `config` as for portfolio samples, below. The samples then publish to production, where fixtures live, so one extraction runs them all, and `expect`'s `documents` can name both the samples' and the fixtures' configs. The Fallback example in `portfolio.md` is one.

### Fingerprint samples (the page's own code blocks)

To test a fingerprint sample as the page shows it, mark the sample itself instead of using a fixture. The runner uploads it as written (comments and all) to a **sample doc type** named `docs_ci_sample_<page>__<testId>…`, published to development. Sensible validates each config on upload, so a sample with invalid syntax fails as `CONFIG_INVALID`. If the example document is in this repo (a `raw.githubusercontent.com/.../v0/assets/pdfs/` link), the runner also uploads it as the doc type's reference document, so the editor opens on it.

**Sample doc types are replaced, not kept:**

- **Replaced on each run.** Every run of a test deletes its sample doc types and recreates them from the page's current samples, so they always match the page.
- **Kept until then,** so the report can link each config to the SenseML editor. Because the names don't change between runs, an older report's editor links show the latest run's configs. For exactly what a run ran, use its extraction link (extraction history is permanent), or the page at the run's commit.
- **Orphans are deleted.** After each page run, `code_tests.py` deletes that page's sample doc types that no test on the page uses any more, for example after you rename or remove a test. It only touches names with that page's prefix (`docs_ci_sample_<page>__`), and `--keep` skips it.

**Portfolio samples:** give each sample's `inline config` a `doc_type` and a `config` name. Samples with the same `doc_type` share a doc type. All the doc types run together as one fingerprint-segmented portfolio:

````markdown
{/* code test {"testId": "fingerprint_example_portfolio", "segment_documents_with": "fingerprints"} */}
{/* inline config {"fragment": "fingerprint", "doc_type": "auto_insurance_quotes", "config": "anyco"} */}
```json
"fingerprint": { ... },
```
{/* inline config {"fragment": "fingerprint", "doc_type": "loss_run_reports", "config": "acme"} */}
...
{/* inline document */}
| Example document | [Download link](https://raw.githubusercontent.com/.../portfolio.pdf) |
{/* inline output */}
```json
{ ..., "documents": [{"configuration": "anyco", "startPage": 0, "endPage": 0, ...}, ...] }
```
{/* expect {"compare": "documents"} */}
{/* code test end */}
````

`expect`'s `documents` work as for fixtures, with the samples' `config` names. Leave `documents` out to check the documents in the page's example response instead (an `inline output` with a `documents` list: each item's `configuration`, `startPage`, and `endPage`, 0-based as the API returns them).

**Standalone samples:** `expect {"compare": "fingerprint"}` runs one `inline config` (a whole config, or a `"fingerprint"` fragment) as a standalone extraction in a doc type with strict [fingerprint mode](https://docs.sensible.so/docs/fingerprint-mode), where Sensible runs a config only if its fingerprint passes. `passes` is the page's claim. Each of `variants` reruns the config with the listed tests (0-based indexes into `fingerprint.tests`) replaced by a match no document has, so you can test a scoring claim, such as "if 2 out of 3 pass, the config passes":

```markdown
{/* expect {"compare": "fingerprint", "passes": true, "variants": [{"break": [0], "passes": true}, {"break": [0, 1], "passes": false}]} */}
```

The config as written and each variant is one extraction. A mismatch fails as `FINGERPRINT_DRIFT`.

| Marker or option | Meaning |
| --- | --- |
| `{/* inline config {"fragment": "fingerprint"} */}` | The next code block is a `"fingerprint": { ... },` excerpt. It runs wrapped in `{ "fingerprint": { ... }, "fields": [] }`. |
| `{/* inline config {..., "doc_type": "...", "config": "..."} */}` | One of a portfolio test's samples: the doc type and config name it runs as (lowercase letters, digits, underscores). Repeatable. |

**Tables of claims:** tag the table with one comment, and check it with one table test that has a row entry for each table row, in order (like a Doc Detective test and its steps). The table itself has no other markers, so readers see it unchanged:

```markdown
{/* table test {"testId": "portfolio_failures_tests", "table": "portfolio_failures", "segment_documents_with": "fingerprints", "description": "..."} */}
{/* inline document */}
| Example document | [Download link](https://raw.githubusercontent.com/.../portfolio_bank_paystub_tax.pdf) |

{/* table {"tableId": "portfolio_failures"} */}
| document | failing test | ... | result |
| -------- | ------------ | --- | ------ |
| tax return, pages 1–2 | ... | ... | Sensible doesn't return a tax return. |
| tax return, pages 1–2 | ... | ... | Sensible returns the tax return as pages 1–8, ... |

{/* row {"rowId": "first_test_fails", "fixture": {"name": "fixture_fp_demo_first_fails"}, "expect": {"compare": "documents", "documents": []}} */}
{/* row {"rowId": "last_test_fails", "fixture": {"name": "fixture_fp_demo_last_fails"}, "expect": {"compare": "documents", "documents": [["fixture_last_fails", 1, 8]]}} */}
{/* table test end */}
```

A row's keys are marker names with the same options (`fixture`, `expect`), so a row converts to a code test and back mechanically: `rowId` becomes `testId`, each key becomes its marker, and the table test's `inline document` and `segment_documents_with` move onto the code test. The runner checks the structure, not the prose: the tag and the test must name each other, and the test needs exactly one row entry per table row. Adding or deleting a row (or losing a comment in an editor) without updating the test fails with `DOCS_MALFORMED`. It doesn't compare a row's text with its `expect`. The tag is the hint that the table and its test change together. Each row runs as its own test, `<testId>__<rowId>`, and the report says which table row it checks.

### Classification claims

For a claim about which files Sensible classifies, a code test sends files from the repo to the classify endpoint (`POST /classify`), each with a content type, restricted to one **fixture** doc type, and checks the page's claim for each. Sensible classifies by the fixture's description, so describe the test files in its `.doctype.json`. The test needs no inline document, config, or output.

```markdown
{/* code test {"testId": "classify_csv_not_supported", "description": "Sensible doesn't classify CSV files"} */}
{/* fixture {"name": "fixture_spreadsheet_classify"} */}
{/* expect {"compare": "classification", "requests": [{"file": "commission_statement.csv", "as": "csv", "classified": false}]} */}
{/* code test end */}
```

| Marker or option | Meaning |
| --- | --- |
| `{/* fixture {"name": ...} */}` | Exactly one: the doc type to classify as. Persistent in the test account, kept in step with the committed files like any fixture. The report links it to the SenseML editor. |
| `requests` | Each request names the file it sends with exactly one of `file` (a path in the fixture's folder) or `docs_pdf` (a file name in `assets/pdfs/`), the same rule as reference documents; symlinks are resolved first, so a request can't send other repo files. Each request also has `as`, the `Content-Type` header to send, named by file extension (`pdf`, `xlsx`, `xls`, `xlsm`, `xlsb`, or `csv`; the runner expands it to the MIME type), or `content_type` with the MIME type itself, for a type without an extension name. It also has `classified` (the page's claim: whether Sensible classifies the file as the fixture), and optional `label` (a name for the request in reports, for example `"Python SDK"`). |

**What counts as "not classified":** a 400 or 415, which is how `/classify` rejects a file (for example "Missing request body", "Could not determine the content type of the document", or "No match found for document"). Any other response says nothing about the file, so the test fails as `RUNNER_ERROR` instead of passing a "not classified" claim: a 401, 429, or 5xx, or a 200 that doesn't name the fixture (each request allows only the fixture's doc type).

The report shows each request's `curl` command, with every value from the page shell-quoted (run it from the repo root; the key stays an environment variable), and links each file relative to the report, so the links open from a local checkout. Classification is compared exactly: Sensible's answer is the claim, so there's no judge and no envelope. A mismatch fails as `CLASSIFICATION_DRIFT`. Each request is one API call, not an extraction.

**Renamed markup:** `{/* example config/document/output */}` are now `{/* inline ... */}`; `example config {"fixture": ...}` is `{/* fixture {"name": ...} */}`; `example output {"expect": ...}` is `{/* expect {"compare": ..., "documents": ...} */}`; and `"segment"` is `"segment_documents_with"`. The old forms fail with `DOCS_MALFORMED`, naming the new markup.

**If someone edits a fixture in the app:** before each run, the runner compares the fixture's doc type settings and its published config with the committed files. It also checks the reference documents (missing, or linked to another config). It restores anything that differs, checks the restore took (the test fails if it didn't), and the test passes **with a `[fixture]` warning** that names each difference. CI lists these warnings on the run's summary page, for example `config …: $.fingerprint.tests[1].match[1].text: committed "Form 1040-SR", test account "Form 1040"`. An unpublished draft in the app doesn't affect tests. To check fixtures without changing anything, run `code_tests.py --file PAGE --check-fixtures`. It lists each fixture as `OK` or `DRIFT` (with the differences) and exits 1 if any differ.

### Record-only claims

Some tested claims don't need a rerun, and a page with a dozen of them would fill its HTML with markup. A record-only claim has no test markup. Instead, its section carries one comment listing the IDs of the record-only claims in that section:

```
{/* tested claims {"ids": ["ocr_if_missing_match_array", "ocr_if_missing_ocrs_every_page"]} */}
```

Each ID has an evidence record, `testable-claims/pr-<number>-<feature>/<claim_id>.json`, in a folder for the docs PR that tested it, named for the PR and the feature it documents, in kebab case: `testable-claims/pr-825-ocr-if-missing/` for the OCR preprocessor's `ocrIfMissing` claims. The folder name starts with the record's `docs_pr`, each PR has one folder, and its `page` field ties it to its page, so one PR's folder can hold claims from several pages. The folder sits beside `fixtures/` rather than in it: fixture folders are test-account doc types the runner restores before each run, and nothing runs a record. A record has: the claim as tested, each run (config, document, response, environment, account, expected and actual fields, extraction ID), the verdict, any engine bug or page change it led to, and who approved recording it. The files it cites sit in `testable-claims/pr-<number>-<feature>/files/` with their SHA-256 hashes, so the run can be recreated and an edit is caught. Runners ignore the comment, so a record-only claim never counts as "not run".

`python3 codetests/evidence.py check` validates every record (schema, file hashes, and that the page's comment lists the claim in the record's section); a unit test runs the same check. CI annotates records whose newest run is more than six months old (`evidence.py stale`), without failing. `evidence.py sqlite FILE` loads every record into a SQLite database, one table per level (`claims`, `runs`, `run_fields`, `files`), keyed by the records' own IDs; `SQLITE_TABLES` in `evidence.py` is the schema.

### Rules

- Test IDs are lowercase letters, digits, and underscores, and unique across all tests on a page. Name them for what they check, prefixed by surface: `app_...` for UI tests, `extract_...` for code tests, `classify_...` for classification claims.
- `inline`, `fixture`, and `expect` markers go inside a `{/* code test */}` (a table test takes only `inline document`; its rows hold `fixture` and `expect`), never a Doc Detective `{/* test */}`. A code test has at most one `expect`, and `fixture` or `segment_documents_with` needs one.
- A fixture's `.doctype.json` file name and its `"name"` must match, both prefixed `fixture_`. Each reference document in its `manifest.json` names its file with exactly one of `file` (a path in the fixture's folder) or `docs_pdf` (a file name in `assets/pdfs/`, used in place, never copied). Files can be PDFs or spreadsheets (`.xlsx`, `.xls`, `.xlsm`, `.xlsb`, `.csv`), uploaded with the matching content type. A fixture's folder holds everything it needs except docs PDFs.
- Put comments between list items, not inside a numbered list, so ReadMe's numbering doesn't break. A comment indented inside a list item (like the document marker above) is fine.
- Configs may use `/* */` comments and trailing commas: Sensible accepts both. Output blocks may use comments and `[...]` (or the older `...`), but no trailing commas: Sensible never outputs them. Neither may have duplicate keys or `NaN`.

## What a code test checks

1. **Syntax**, before any network call. Errors name the line in the page.
2. **The example document link resolves.**
3. **Extraction.** The config is uploaded as written to the test's own sample doc type (`docs_ci_sample_<page>__<testId>`) in the docs test account, published to development, and extracted. The doc type has only that config, and the runner checks Sensible used it. The doc type stays until the test's next run, so the report links to the config in the SenseML editor (see [sample doc types](#fingerprint-samples-the-pages-own-code-blocks)).
4. **Comparison** with the extraction's output: Sensible's `parsed_document`, plus, when the config has a [postprocessor](https://docs.sensible.so/docs/postprocessors), a top-level `"postprocessorOutput"` key holding the response's `postprocessorOutput`. That's how pages document postprocessor output, for example `{"postprocessorOutput": {"custom_object": {...}}}` or, for the XML postprocessor, a string. An output block without `"postprocessorOutput"` compares with `parsed_document` alone, as before; the record lists an undocumented `postprocessorOutput` as a left-out field. A config whose own field ID is `postprocessorOutput` and that has a postprocessor fails with `CONFIG_INVALID`, since the two can't be told apart. Envelope builds and `--probe-blank` use the same output.
   - Every key and value the page shows must match. Keys the page leaves out are ignored.
   - `[...]` marks what the page abridges, and it isn't checked: a value (`"created": "[...]"`), an object member, or the rest of an array (`[a, b, [...]]`, `[a, [...], z]`). An array without a mark must match in full. After a colon, `"rows": [...]` means an array whose items aren't checked.
   - Inside a string, `[...]` stands for any run of text: `"Fictional University [...] College Algebra 3 C"` checks that the value starts and ends that way. A string can have several. Plain `...` inside a string is literal text, so dot leaders like `"Total ........ 3"` compare exactly.
   - The older `...` and `…` still work as a value, member, or array item. New pages use `[...]`.
   - Values are compared exactly: `true` doesn't match `1`; `1` matches `1.0`.
5. **The LLM judge**, for values that differ and that an LLM method produced (Query Group, List, NLP Table, at any depth in the config, including sections, conditionals, and fallback chains). A value counts as LLM-produced when a key on its path is an LLM field's ID. Under `postprocessorOutput` that's the same rule, so `"postprocessorOutput": {"phone": {...}}` goes to the judge when `phone` is a Query Group query, but a value the postprocessor renamed, combined, or returned as a bare string is compared exactly: the runner can't tell which fields fed it. The judge sees each value, the field's declared type with that type's example from `types.md`, and the whole field. It answers pass, partial, or fail with a confidence. Layout values are never sent to the judge.
6. **The regression envelope**, for every LLM field, whatever happened above.
7. **The record**: everything above, saved as `output/code-tests/<testId>.json` (shape: `schemas/record.schema.json`). Every report reads records.

| Result | Meaning |
| --- | --- |
| Pass | Everything matched, or the judge passed it with confidence of at least 0.7. |
| Pass with warnings | The judge was unsure (partial, or a low-confidence pass), or the output is outside its envelope. |
| Fail | See the category below. |

| Failure category | Meaning |
| --- | --- |
| `DOCS_MALFORMED` | The markup or a code block is broken. |
| `DOCUMENT_UNREACHABLE` | The example document link (or the blank page) doesn't resolve. |
| `CONFIG_INVALID` | Sensible rejected the config. |
| `EXTRACTION_ERROR` | The extraction didn't complete, or used the wrong config. |
| `OUTPUT_DRIFT` | A layout value in the documented output doesn't match. |
| `SEGMENTS_DRIFT` | A portfolio extraction's documents don't match the ones the page claims. |
| `FINGERPRINT_DRIFT` | A standalone fingerprint sample passed when the page claims it fails, or the reverse. |
| `CLASSIFICATION_DRIFT` | Sensible classified a file when the page claims it doesn't, or the reverse. |
| `LLM_DRIFT` | The judge failed an LLM value. |
| `JUDGE_UNAVAILABLE` | LLM values differ and there's no Anthropic key. |
| `JUDGE_ERROR` | The judge couldn't decide. It fails closed: an undecided value is never a pass. |
| `ENVELOPE_INVALID` | A saved baseline doesn't match `schemas/envelope.schema.json`. |
| `RUNNER_ERROR` | The test couldn't run: an unexpected error in the runner or its setup, such as a key with stray whitespace. The message is recorded with keys redacted, and the traceback is in the log. |

Everything is deterministic except what's labeled **judge**: an LLM decided it, and the same input can get a different verdict on another run.

## Regression envelopes

An envelope is a baseline of what each LLM field's output normally looks like across several runs: null rate, output type, JSON type, value and source-text formats (digits become `9`, letters `a`), length and value ranges, unit, confidence signal, and item counts of lists and tables. A run outside the baseline is a **warning**, never a failure: the judge asks whether the docs are still right; the envelope asks whether the product's behavior shifted.

| Judge | Envelope | What it suggests |
| --- | --- | --- |
| pass | outside | The docs hold, but the feature's behavior changed. |
| fail | outside | Something new. Likely a regression: report it to engineering. |
| fail | within | The product varies this way normally, so the page claims something it doesn't reliably deliver. Fix the docs. |
| couldn't decide | either | Fix the judge problem; the envelope says whether the product shifted. |

Baselines live in `envelopes/<testId>.json`; commit them. A baseline records its config's SHA-256, so changing the config makes it stale. To accept new behavior, rebuild (`--build-envelope 10`); to record rare variants, extend (`--extend-envelope 10`). Neither runs on a fixture page unless `DOC_EXAMPLES_ENVELOPES_DIR` points elsewhere, so a fixture can't overwrite the real baselines. Tuning is in `config/envelope.json`.

## Reports

**In CI:** each run's page (Actions > the run) shows a summary: each test's result, what it checked, any warnings, and the details of any failure (`report.py summary`). It links to the full HTML report, which is uploaded unzipped, so it opens in the browser (you need to be signed in to GitHub). The failure issue links to it too. The zipped artifact still has the raw records and Doc Detective's results; `gh run download` can't fetch the unzipped report yet ([cli/cli#13012](https://github.com/cli/cli/issues/13012)), so download it from the run page.

**Usage line:** each report's header shows the docs test account's Sensible usage, so testing costs stay visible:
- **This run:** extractions, and API requests (a lower bound: the SDK's own polling isn't counted). `code_tests.py` writes these to `output/run.json`.
- **Month to date:** fetched from Sensible (`GET /extractions`, since the 1st, UTC) **after the tests run**, when the report is built. It shows extractions, total `charged`, and how many came from test runs (document names starting `ci__`). Sensible is the source of truth: local runs, CI, and app use all count, and there's nothing to persist between runs.
- **Budget (optional):** set `DOC_TESTS_MONTHLY_BUDGET` to a monthly extraction budget (in charged extractions; Sensible doesn't report a month's API requests, only extractions). The line shows usage against it: a warning at 80%, a failure chip at 100%. It's informational: it never stops a run. What does stop a run is a hard cap of 20 extractions per run (`DOC_TESTS_MAX_EXTRACTIONS` overrides it): an extraction past the cap fails its test with `RUNNER_ERROR`, so a page that grows, or a bug, can't spend the test account's budget.

- **`output/report.html`**: every test in page order, sections collapsed unless they need attention, judge verdicts with the full prompt and output, envelope results with the baseline. Test sections are labeled UI test or Code test.
- **Text summary**: printed per code test; the failure issue quotes it.
- **Failure issue** (CI): one standing issue labeled `doc-detective`, with failed UI steps, failed code tests, and a triage table pairing each judge failure with its envelope state.
- **Envelope issue** (CI): one standing issue labeled `doc-detective-envelope`. It comments only when the breaches change, and closes when a run is back within the envelope.
- **Proposed fix** (CI): for a documented-output mismatch, a draft PR from `doc-detective/getting-started-fixes` that rewrites the mismatched values. It isn't proposed for an output block with comments or abridgement (`[...]` or `...`): rewriting it would undo the abridgement. Review it: the difference can be a product regression, which the fix would codify.

`sample-reports/` has two example reports from the fixtures.

## CI

`.github/workflows/doc-tests.yml` runs every tested page, by priority. `test-pages.json` lists each page with test markup and its priority:

| Priority | When it runs | Pages |
| --- | --- | --- |
| 1 | Weekly (Mondays, 15:00 UTC) | Getting started |
| 2 | Monthly (the 1st, 15:30 UTC) | Fingerprint, Portfolios |
| 3 | On demand only | |

A push to `v0` also runs each priority 1 or 2 page whose tests, watched files (the entry's `watch`, such as its fixtures and example documents), or this tooling changed. A push that changes only a page's prose, such as a ReadMe save, skips it: `should_run.py` compares what the page's tests run (markup, configs, documents, expectations, and each tagged table's row count) before and after the push. Priority 3 pages never run on push. Never on pull requests. Changes to `reports/`, `sample-reports/`, this README, and `TEST-MATRIX.md` don't trigger runs (`NOT_TOOLING` in `plan_runs.py`, mirrored as `!` paths in the workflow). To run on demand: Actions > Doc tests > Run workflow, with a priority (1, 2, 3, or all) or one page's path.

`plan_runs.py` decides which pages a run tests (the plan job prints why, per page, on the run's summary). It fails, and so does the unit-test step, if a page has test markup but isn't in `test-pages.json`, so a new page can't be left out of CI by accident. If planning fails in a push or scheduled run, no page runs, and one standing issue labeled `doc-tests-plan` opens (the `plan-failed` job). A schedule whose priority has no pages also fails, so it can't pass while testing nothing. **To add a page:** add an entry with its priority, a `name` (artifact names), a `title` (the page's name in issue and fix PR titles), its own `issue_label`, any `watch` globs, a `timeout_minutes` for its test step (1 to 40; the job's timeout is 45), and whether it has UI tests (`ui`), gets proposed fixes (`propose_fixes` with a `fix_branch`), or has regression envelopes (`envelope_issue`). The description in `test-pages.json` explains each field.

Pages run one at a time (they share doc types in the test account), each as its own job with the same steps. Runs that would overlap wait in a queue (`queue: max` on the test job's concurrency group) rather than cancelling each other; the plan job is outside the group, so a push that tests nothing never queues. Only the test job can write (issues, the fix PR), plus `plan-failed`, which can only open its issue; the rest of the workflow is read-only. Each job's steps: unit tests, the secret classification check, `run.sh`, scrub, leak check, then the summary, report upload, and, on failure, the page's standing issue (labeled with its `issue_label`), plus the proposed-fix PR and envelope issue (labeled `<issue_label>-envelope`) where configured. Every job gets the repo secrets `SENSIBLE_TEST_EMAIL`, `SENSIBLE_TEST_PASSWORD`, `SENSIBLE_TEST_API_KEY`, and `ANTHROPIC_API_KEY`; keep them in step with `config/secrets.txt`, which `scrub.sh` scrubs from reports. `run.sh` scrubs last, and the workflow scrubs again as its own step before uploading reports, so a cancelled or timed-out run never uploads Doc Detective's plain-text password. An optional repo variable `DOC_TESTS_MONTHLY_BUDGET` shows usage against a monthly extraction budget in the report. Extractions per run: Fingerprint 12 (5 table rows, 4 portfolio samples, 3 strict-mode runs), Portfolios 1, OCR preprocessor 1.

**Secrets fail closed.** Doc Detective writes typed text, including the test account password, into its reports in plain text ([doc-detective#204](https://github.com/doc-detective/doc-detective/issues/204)), and a scrub alone fails open. So `check_secrets.py` runs after every scrub:

- **Leak scan:** every file under `output/`, any type, is searched for each secret in `config/secrets.txt`, as written and JSON-, HTML-, URL-, and base64-encoded, and for credential-shaped strings nobody registered (Anthropic keys, bearer tokens, GitHub tokens, AWS keys). Any hit fails the run. In CI, nothing is published (docs-fix PR, issues, artifact) unless the "Check for leaked secrets" step passes. It never prints a value.
- **Coverage**, so a future secret can't be missed: the run fails if a `${{ secrets.X }}` in the workflow, a `$VAR` in a page's test markup, or a variable in `.env` is in neither `config/secrets.txt` nor `config/public-vars.txt`, or if the "Check for leaked secrets" step doesn't receive every secret the workflow uses. CI runs this first (`--coverage-only`, no secrets needed).

**To add a secret:** add its variable name to `config/secrets.txt`, pass it to the steps that need it **and** to "Scrub reports" and "Check for leaked secrets". If you miss one, the coverage check fails and says which. A variable that's safe to publish goes in `config/public-vars.txt` instead. The workflow pins its actions to commit SHAs and its Python dependencies to hashes (`requirements.txt`, compiled from `requirements.in`), since the job holds these secrets.

## Self-test pages

`tests/pages/` has copies of the getting started page whose example document link points at an altered PDF: one with a wrong premium (fails), one with a reformatted phone number (passes, envelope warning). Run one with `run.sh` to see a failure and an envelope warning in the report. `tests/pages/build_fixtures.py` regenerates the copies from the real page. Their links point at this branch's raw URLs; repoint `BRANCH` after it merges.

## Code layout

| Path | Contents |
| --- | --- |
| `run.sh`, `code_tests.py`, `report.py` | Commands. `report.py` has `html`, `verify-ui`, `issue`, `summary`, and `envelope-issue`. `should_run.py` decides whether a push changed what a page's tests run. `test_matrix.py` writes `TEST-MATRIX.md` (every test, its claim, priority, and last saved result) and `reports/<name>.json`. `plan_runs.py` decides which pages a CI run tests, from `test-pages.json` (each tested page and its priority). |
| `codetests/markup.py` | Reads a page's tests and checks the markup rules. |
| `codetests/jsonish.py` | Parses code blocks: comments, trailing commas, `[...]` and `...`. |
| `codetests/compare.py` | The comparison, coverage notes, and proposed fixes. |
| `codetests/fields.py` | Which output keys LLM methods produce, and their declared types. |
| `codetests/judge.py` | The LLM judge. Prompts: `prompts/judge/`; model, thresholds, and output schema: `config/judge/`. |
| `codetests/envelope.py` | Regression envelopes. |
| `codetests/sensible.py` | The Sensible API calls. |
| `codetests/record.py` | The record each code test produces. |
| `codetests/results.py` | One result per test from every runner, and the page's overall result. |
| `codetests/kinds/` | The claim kinds, one module each (see `kinds/__init__.py`), and their shared helpers (`common.py`). |
| `codetests/samples.py` | Sample doc types: the page's own samples, named for their page and test. |
| `codetests/runner.py` | Runs a code test through its kind, builds envelopes, probes the blank page. |
| `codetests/reports/` | Text summary, failure issue, envelope issue, report.html, and their shared wording and HTML parts. Report links to repo files are relative to where the report is written. |
| `fixtures/<group>/` | Test-account fixtures: doc type and config files, a `manifest.json` of reference documents, and the fixture's own files. A push that changes a fixture's folder reruns only the pages whose tests use it. |
| `tests/pages/` | Self-test pages for the tooling (see [Self-test pages](#self-test-pages)). |
| `codetests/provenance.py` | The commit, uncommitted changes, time, and environment that reports and saved results record. |
| `codetests/evidence.py`, `testable-claims/` | Record-only claims: validation, staleness, the SQLite load, and the committed records. |
| `TEST-MATRIX.md`, `reports/` | Generated: the claims matrix, and saved evidence (report.html and results JSON per page). |
| `prompts/` | Prompts the tooling sends to an LLM, one folder per use. `prompts/judge/`: the judge's system prompt, user prompt, and per-claim template, which `codetests/judge.py` loads into variables at import (`$name` placeholders filled per run). |
| `config/`, `schemas/` | Judge model, thresholds, and output schema, envelope tuning, the secrets list; record (and each kind's section, in `schemas/kinds/`), result, and envelope schemas. |

## Known limits

- The envelope measures top-level LLM fields; LLM fields nested in sections aren't measured.
- A list property or nested key with the same name as a layout field ID elsewhere in the config is routed by that layout field.
- A rare legitimate variant missing from a baseline's runs warns until the baseline is extended.
- The fixtures' "likely regression" is really a changed PDF. Recording each example document's hash in its baseline would make that read as a stale baseline instead.
