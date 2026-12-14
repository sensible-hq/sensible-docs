# Fingerprints, Fingerprint Mode, and fallbacks: what's hard to explain, and a simpler model

Status: superseded by [proposal-compatible.md](proposal-compatible.md), which keeps backward compatibility. This doc still holds the full list of difficulties and the current-design mockup. Written while documenting sensible-hq/sensible#3215 (sensible-hq/sensible-docs#868).

## TL;DR

- **The problem:** fingerprints, Fingerprint Mode, and the fallback type each make sense alone, but together they behave differently depending on whether a request is standalone or a portfolio, and on how the portfolio is split. The same strict setting fails a standalone request with a 400, reports a skipped portfolio document in `errors`, and silently drops a fallback type's pages. "Fallback" names two unrelated features. The same fingerprint JSON means different things in the two syntaxes.
- **The proposal:** one three-step model for every mode. Step 1 finds documents. Step 2 chooses configs within each document's type, with one clearly named policy for when no fingerprint matches. Step 3 sends every leftover, whether an unclaimed page or a skipped document, to a catch-all type, or reports it with a reason. Nothing is dropped silently.
- **First asks for engineering:** report the silent strict-mode fallback drop, warn at publish time when a strict doc type has no fingerprinted configs, and send strict-skipped documents to the fallback type.

## What the docs have to say today: a mockup

The following mockup is the Fingerprint Mode page written to cover the current design completely. Every sentence is true of the engine as of 2026-12-02, from the runs and code cited below. Exceptions are in bold. The page needs 10 of them to describe one setting.

> **Fingerprint mode**
>
> Fingerprint Mode determines what Sensible does when none of a document type's configs' fingerprints pass.
>
> If one or more fingerprints pass, Sensible runs only the configs that pass, in either mode. Configs without fingerprints don't run, **even if they'd extract more data**. So adding a fingerprint to one config can stop a different config from running.
>
> If no fingerprint passes:
>
> - In normal mode, Sensible runs the configs that don't have fingerprints, **unless every config has a fingerprint, in which case it runs all of them**. In the API, normal mode is `fallback_to_all`, **although it doesn't run all configs**.
> - In strict mode, Sensible doesn't extract the document. What happens next depends on the request:
>   - In a standalone extraction, the request fails with a 400 error.
>   - In a portfolio that an LLM segments, **the request succeeds**. Sensible skips the document and lists it in the response's `errors` array, with its page range. **Sensible doesn't extract the skipped document with the fallback document type, even if you name one.**
>   - In a portfolio that fingerprints segment, Sensible ignores Fingerprint Mode, **except for the fallback document type**. A fallback document type in strict mode extracts nothing, **and Sensible doesn't report the pages it left out**.
>
> **Note:** `fallback_to_all` is unrelated to the Fallback Type parameter. A fallback document type in `fallback_to_all` mode falls back to its configs without fingerprints. A fallback document type in strict mode doesn't fall back.
>
> If you turn on strict mode for a document type with no fingerprinted configs, Sensible never extracts a document of that type: every standalone request fails, every document an LLM assigns to the type is skipped, and as a fallback type in fingerprint segmentation it drops every unmatched page without an error. Sensible doesn't warn you when you publish.
>
> **Configs without fingerprints in portfolios**
>
> When fingerprints segment a portfolio, a config without a fingerprint never matches a page. Sensible reports a document type with no fingerprinted configs in `errors`, **and reports each config without a fingerprint only if it finds no documents at all**. **The exception is the fallback document type, whose configs without fingerprints are the ones that run, and which Sensible doesn't report.**
>
> **Fingerprint syntax**
>
> If you use a config in both standalone and portfolio requests, write its fingerprint in portfolio syntax, **except that in a portfolio an LLM segments, Sensible evaluates it in standalone syntax**: it ignores the Page and Offset parameters, and the config passes when 50% of the matches pass instead of all of them. A flat array `[A, B]` means "A, then B on a later line" in standalone syntax, and "A and B anywhere on the same page" in portfolio syntax. A fingerprint written in standalone syntax in a portfolio that fingerprints segment applies to any page, so the document continues until another document's first page matches.

## The same page under the proposed model: a mockup

The following mockup is the same page written for the model this doc proposes. It uses the proposed names, `when_no_fingerprint_matches` and `catch_all_type`. Nothing in it varies by request kind: it holds for standalone requests and for portfolios split either way. The one difference, that a standalone request has no catch-all type, falls out of the last sentence (see the table in [A simpler model](#a-simpler-model)).

> **When no fingerprint matches**
>
> For each document, Sensible runs the configs whose fingerprints pass. If none pass, the document type's When No Fingerprint Matches setting either runs the configs without fingerprints (`run_configs_without_fingerprints`) or skips the document (`skip_document`). Sensible extracts a skipped document using the request's catch-all document type if you name one, and otherwise lists it in the response's leftovers, with its page range and the reason.

## Why this doc exists

Documenting one engine PR, strict Fingerprint Mode in LLM-segmented portfolios, took a section of prose, nine tested claims, and one erratum. Each rule makes sense locally. Together they don't add up to a model a customer can hold in their head. Customer B's history shows the cost: customer success recommended strict mode to fix a config-choice problem, and strict mode silently dropped whole documents instead. That led to sensible#3215.

This doc lists the difficulties, then proposes one model that covers every case, and the engine changes that model would need.

## The moving parts today

| Level | Setting | Values | Applies to | What it does |
| --- | --- | --- | --- | --- |
| Request | endpoint | a doc type in the path, such as `/extract_from_url/{document_type}`; or none, with a `types` list in the body, such as `/extract_from_url` | Both: it's the choice between them | Standalone extraction, or portfolio extraction |
| Request | `segment_documents_with` | `fingerprints` (default), `llm` | Portfolio | How to split the portfolio into documents |
| Request | `fallback_type` | a doc type | Portfolio | Catch-all for pages no doc type claims |
| Doc type | Description | text | Portfolio, `llm` segmentation only | What the LLM classifies documents by |
| Doc type | `fingerprint_mode` | `fallback_to_all` (app: "normal"), `strict` | Both, unevenly: standalone; each document in `llm` segmentation; only the fallback type in `fingerprints` segmentation | What happens when no config's fingerprint passes |
| Config | `fingerprint` | standalone syntax or portfolio syntax | Both: standalone syntax chooses configs (standalone, and per document in `llm` segmentation); portfolio syntax finds page ranges (`fingerprints` segmentation) | Whether a config applies to a document, and, in `fingerprints` segmentation, where documents start and end |

## Difficulties

### 1. "Fallback" means two unrelated things

`fingerprint_mode: "fallback_to_all"` falls back to the configs without fingerprints. `fallback_type` falls back to another doc type for unclaimed pages. They interact: a fallback type in `fallback_to_all` mode runs its unfingerprinted configs, and the same fallback type in `strict` mode runs nothing. A sentence that's correct reads like a riddle: "a fallback type whose Fingerprint Mode isn't fallback-to-all doesn't fall back."

Also, the value `fallback_to_all` doesn't do what it says. It doesn't run all configs. It runs the configs *without* fingerprints, and runs all of them only when every config has a fingerprint.

### 2. Fingerprint Mode applies in some places and not others, and the rule has changed twice

| Where a fingerprint is checked | Does Fingerprint Mode apply? | Source |
| --- | --- | --- |
| Standalone extraction | Yes | `fingerprints.ts:125`; `fingerprint-mode.md` |
| LLM-segmented portfolio, choosing configs per document | Yes, since sensible#2812 and #3215 | `llm-classifier.ts:123`; run `33d07558` |
| Fingerprint-segmented portfolio, matched documents | No | `multi-extract.ts`: the config is chosen by segmentation itself |
| Fingerprint-segmented portfolio, the fallback type | Yes, since sensible#3523 | `multi-extract.ts:500`; runs `4ecee0ff` vs `a4dc5deb` |

Until this PR, the docs said "Sensible ignores Fingerprint Mode for portfolio files." That was true when written. It became wrong one engine PR at a time, and nobody noticed. The current true statement takes three clauses.

### 3. Strict mode fails three different ways

| Context | What strict mode does when no fingerprint passes | Visible to the caller? |
| --- | --- | --- |
| Standalone | The request fails with a 400 | Yes, as a failed request |
| LLM portfolio | Drops the document, adds an `errors` entry with its page range | Yes, in `errors` |
| Fingerprint portfolio, fallback type | Drops the unclaimed pages | **No**: no document, no `errors` entry (run `4ecee0ff`) |

The same setting produces a hard failure, a soft reported skip, and a silent drop.

### 4. Adding a fingerprint to one config switches off another config

Configs without fingerprints run only when every fingerprinted config fails. So if a doc type has an unfingerprinted LLM config that works on every document, adding a fingerprint to a *different* config stops the LLM config from running on any document that fingerprint matches. That's what normal mode is for, but nothing in the config you edited says it, and it's the opposite of how "add a more specific config" works in most rule systems, where the general rule stays as a backstop.

### 5. Strict mode plus no fingerprinted configs means "never extract"

Strict mode is a doc type setting, so you can turn it on for a doc type whose configs have no fingerprints. Every standalone request then returns 400, and every LLM-portfolio document of that type is dropped (run `3b7a52df`). Nothing warns at publish time.

### 6. "Unidentified" has two meanings, and the fallback type catches only one

- A document the LLM can't assign to any doc type: the fallback type extracts it.
- A document assigned to a doc type whose fingerprints all fail, in strict mode: dropped, and the fallback type never sees it (run `142f3f70`).

To the customer both are "documents Sensible couldn't handle." Only one goes to the catch-all.

### 7. One fingerprint, two syntaxes, opposite meanings for the same JSON

- In standalone syntax, a flat array `[A, B]` is a *chained* match: in order, on separate lines. In portfolio syntax, the same `[A, B]` in a test's Match parameter is *unordered*: same page, any order, any lines (`fingerprint.md`, chained matches table).
- Standalone syntax passes at 50% of matches. Portfolio syntax needs every match in a test.
- Sensible converts between them silently. A standalone fingerprint used in fingerprint segmentation becomes a `"page": "any"` test, so a document extends until another document's first page. In our runs, the Anyco fingerprint swallowed the next two pages, another insurer's quote, as one Anyco document (run `9bb87139`).
- In LLM mode, a portfolio-syntax fingerprint is evaluated in standalone syntax: its `page` and `offset` are ignored, and it passes at 50%. A fingerprint tuned for fingerprint segmentation can behave differently when the same doc type is used in LLM mode.

### 8. `errors` is a mixed bag

The portfolio `errors` array holds a doc type with no fingerprints (no page range), a config with no fingerprints (reported only when no documents were found), and a document skipped in strict mode (with a page range). The schema has to describe all three with optional fields, and the strict-mode fallback drop from difficulty 3 isn't in it at all.

### 9. Which layer decides what depends on the segmentation mode

- In LLM mode, the LLM picks the doc type, then fingerprints pick the config. Two layers.
- In fingerprint mode, fingerprints pick the page range, doc type, and config at once. One layer.

That's why Fingerprint Mode can't apply to matched documents in fingerprint mode: there's no second step for it to act on. It's also why a config without a fingerprint is invisible to fingerprint segmentation but fine in LLM segmentation. A customer switching modes changes which of their configs can ever run.

## A simpler model

One pipeline, the same three steps for every request: standalone, portfolio split by `llm`, and portfolio split by `fingerprints`. Each step has one job and one place to configure it. Only step 1 varies by request kind. Steps 2 and 3 follow the same rule in all three, as the table below shows.

```mermaid
flowchart TD
    A["1. Find documents<br/>page ranges + doc type"] --> B["2. Choose configs<br/>within the doc type"]
    B --> C["3. Handle the leftovers<br/>pages or documents nothing extracted"]
```

| Step | Standalone | Portfolio, `llm` | Portfolio, `fingerprints` |
| --- | --- | --- | --- |
| 1. Find documents | **Varies.** No split: the whole file is one document, of the doc type in the endpoint path | **Varies.** The LLM assigns page ranges and doc types from descriptions | **Varies.** Portfolio-syntax page tests (`first`, `last`, ...) assign page ranges and doc types |
| 2. Choose configs | **Same.** Test each config's fingerprint on the document. Run the ones that pass. If none pass, apply `when_no_fingerprint_matches` | **Same** | **Same.** The config whose page tests found the document passes by definition, so it runs. The step also runs, unchanged, on documents the catch-all type picks up |
| 3. Handle leftovers | **Same rule, fewer cases.** No pages can go unclaimed, and there's no catch-all type, so a skipped document is reported in the response instead of failing the request with a 400 | **Same.** Unclaimed documents and skipped documents go to the catch-all type, or are reported | **Same.** Unclaimed page runs and skipped documents go to the catch-all type, or are reported |

What changes from today, by request kind:

- **Standalone:** strict mode's 400 becomes a reported skip.
- **Portfolio, `llm`:** step 2 is already today's behavior. A skipped document now reaches the catch-all type.
- **Portfolio, `fingerprints`:** step 1 stops choosing the config, which moves the config choice into step 2. The catch-all type's policy now applies the same way as any doc type's policy, so a catch-all that skips reports its pages instead of dropping them silently.

**Step 1: find documents.** The output is a list of (page range, doc type), plus any pages no doc type claims. A standalone request skips the split: one document, the whole file, with the doc type in the endpoint path. A portfolio request splits the file with `segment_documents_with`: with `llm`, the LLM decides from descriptions; with `fingerprints`, the default, page-typed tests decide. Step 1 never chooses a config.

**Step 2: choose configs.** The same rule in every mode, standalone included: test each config's fingerprint on the document; run the configs that pass; if none passes, apply the doc type's one policy, `when_no_fingerprint_matches`:

- `run_configs_without_fingerprints` (today's `fallback_to_all`, renamed to say what it does)
- `skip_document`

**Step 3: handle leftovers.** Two kinds of leftover, treated the same way:

- pages step 1 didn't claim
- documents step 2 skipped

The request's catch-all doc type (today's `fallback_type`, renamed, for example `catch_all_type`) extracts them. If there's no catch-all, each leftover is reported in one place, with a reason code: `unclaimed_pages`, `no_fingerprint_match`, `doc_type_has_no_fingerprints`. A leftover is never dropped silently, and standalone strict mode reports the same way instead of returning a 400.

### What this fixes

| Difficulty | How the model resolves it |
| --- | --- |
| 1. Two meanings of "fallback" | Names say what they do: `run_configs_without_fingerprints`, `catch_all_type` |
| 2. Mode applies inconsistently | The step 2 policy applies wherever step 2 runs, which is everywhere |
| 3. Three failure behaviors | Every skip is a leftover, reported the same way |
| 5. Strict with no fingerprints | Publishing warns: "this doc type skips every document" |
| 6. Two kinds of unidentified | Both are leftovers; the catch-all gets both |
| 8. Mixed `errors` | One leftovers list with reason codes and page ranges |
| 9. Layers differ by mode | Same three steps; only step 1's method varies |

Not fixed by renaming: difficulty 4 (a fingerprint switching off unfingerprinted configs) is the policy itself. Two options for engineering: keep it, and show in the app which configs a fingerprint pass will exclude; or add a third policy value that always runs unfingerprinted configs alongside passing ones and lets scoring choose. Difficulty 7 (two syntaxes) needs its own proposal. The smallest step is a publish-time warning when a config's fingerprint syntax doesn't match how its doc type is used.

For the docs topics this would change, and mockups of the parameter tables before and after, see [docs-impact.md](docs-impact.md).

## Asks for engineering, smallest first

1. **Report the strict-mode fallback drop in `errors`** (difficulty 3). It's the only silent case, and a customer can lose pages without knowing.
2. **Warn at publish time** when a strict doc type has no fingerprinted configs (difficulty 5).
3. **Send strict-skipped documents to the fallback type** when one is named (difficulty 6). This is what Customer B needed: skip the wrong config, but don't lose the pages.
4. **Rename `fallback_to_all`** to say what it does, keeping the old value as an alias (difficulty 1).
5. **Adopt the three-step model** for how the engine and the docs describe portfolios, with one leftovers list (difficulties 2, 8, 9).

Items 1 to 3 are behavior changes customers would notice, so they need a changelog entry each. Item 4 is API-compatible.

## Evidence

Every run is on the docs test account, production, 2026-12-02. Records: `scripts/doc-detective/testable-claims/pr-868-llm-fingerprint-mode/`.

| Run | What it shows |
| --- | --- |
| `9f7a9ca3` | LLM, normal: the unmatched quote goes to the unfingerprinted config |
| `33d07558` | LLM, strict: the unmatched quote is dropped, with an `errors` entry |
| `3b7a52df` | LLM, strict, no fingerprinted configs: every document dropped |
| `142f3f70` | LLM, strict, with a fallback type: the dropped quote doesn't reach it |
| `9bb87139` | Fingerprint segmentation, standalone-syntax fingerprint: one document swallows the next |
| `4ecee0ff` | Fingerprint segmentation, strict fallback type: unclaimed pages dropped, no `errors` |
| `a4dc5deb` | Same, normal fallback type: unclaimed pages extracted |

Engine references are to `sensible-hq/sensible` `main` at `29752890e`.
