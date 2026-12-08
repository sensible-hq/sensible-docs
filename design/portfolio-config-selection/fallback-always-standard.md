# The fallback document type always runs as Standard

Status: draft for Frances's review, then for engineering (Horacio). Proposes one behavior change to `fallback_type`, which shipped on 2026-11-16 in sensible-hq/sensible#3523.

## TL;DR

The fallback type always runs as if its Fingerprint Mode were Standard, whatever it's set to. That's the behavior customers already get in a standalone extraction, it removes the silent Strict drop, and the docs need one sentence. The only other change is that a fallback config whose fingerprint passes on an unmatched range would run instead of the configs without fingerprints, matching standalone extraction.

## The proposal

Fingerprint Mode doesn't apply to the fallback document type. Sensible always chooses the fallback document type's configs as if its Fingerprint Mode were Standard (`fallback_to_all`), whatever the document type is set to.

That's one sentence of docs, it uses a mode readers already know, and it's the behavior customers already get when they extract a document on its own.

## What Sensible does today

The summary of sensible#3523 states the rule:

> The fallback runs the configurations a single doc type extraction would pick: the ones without fingerprints, or all of them when every one has fingerprints, or none in `fingerprint_mode: strict`.

The code is `fallbackConfigs` in `src/engine/multi-extract.ts` (L488-509 on `main`). It picks the configs once per request, without looking at any page:

- If the fallback type is Strict, it returns no configs. `fillUnmatchedPages` and the LLM path treat an empty list as "no fallback configured", so the pages are dropped, with nothing in `errors`.
- Otherwise it returns the configs without fingerprints, or all configs if every config has one. It never tests their fingerprints.

The rule is the standalone Standard rule for the case where no fingerprint passes, applied without running the test. It fits the customer it was built for, Customer A. Their bank statement doc type had 8 layout configs with fingerprints and 1 LLM config without one, and they asked for a fallback that each of their existing doc types would use if no fingerprints matched. In the end, they used a separate catch-all doc type as the fallback.

## Why change it

1. **Strict fails silently.** A Strict fallback type extracts no unclassified pages and reports nothing. Every other Strict skip is visible: a standalone extraction returns a 400, and an LLM portfolio adds an `errors` entry. A catch-all that silently catches nothing defeats the reason to name one.
2. **The fallback type gets an implicit third mode.** Everywhere else, Fingerprint Mode means "test the fingerprints, then apply the mode to the result." For the fallback type, Standard means "don't test", and Strict means "drop everything". The docs have to explain this exception separately, next to the rule that fingerprint segmentation ignores Fingerprint Mode for every other document type. Today's draft of `fingerprint-mode.md` (sensible-docs#868) needs a footnote, a paragraph, and a recommendation to get this across.
3. **LLM mode never tests the fallback type's fingerprints.** In fingerprint segmentation, skipping the test is defensible: a page reaches the fallback only after every fingerprint, the fallback type's included, has failed on it. In LLM segmentation, nothing has tested any fingerprint on a range the LLM labeled `unknown`, so the shortcut skips a test that never ran.

## What changes

| On an unclassified page range | Today | Always Standard |
| --- | --- | --- |
| No fingerprint passes, some configs have none | Runs the configs without fingerprints | Same |
| No fingerprint passes, every config has one | Runs all configs | Same |
| No config has a fingerprint | Runs all configs | Same |
| A config's fingerprint passes (50% or more of its matches) | Ignores the pass and runs the configs without fingerprints | Runs the configs whose fingerprints pass |
| Fallback type set to Strict | Extracts nothing, reports nothing | The setting has no effect, so the range runs as Standard |

The first three rows are the common case, a catch-all doc type of LLM configs without fingerprints, and nothing changes there. Only fallback types with a fingerprinted config, or with Strict set, behave differently.

Row 4 matches standalone extraction. In fingerprint segmentation it only happens on a near miss: a fingerprint that passes 50% of its matches across the range but doesn't match all of a test's matches on one page. In LLM segmentation it's the normal case, because no fingerprint ran before.

### Ranges the LLM assigns to the fallback type itself

In LLM segmentation, Sensible offers the fallback type to the LLM as one of the classes, so the LLM can assign a range to it directly. Today that range follows the fallback type's own Fingerprint Mode, like any other document type.

Recommendation: apply Standard there too, so "Fingerprint Mode doesn't apply to the fallback document type" holds without an exception. The other choice keeps it a normal class. That's defensible, but it brings back a rule the docs have to explain: Strict applies to the fallback type's pages only when the LLM picked it on purpose.

## Does it still meet the need

Yes. Customer A's original report called standalone extraction the expected behavior: in a standalone extraction, a document that no fingerprint matched fell back to the LLM config. A standalone extraction with Standard is exactly this proposal, so a mixed doc type acts the same as a fallback as it does on its own. A dedicated catch-all doc type behaves the same either way.

## Compatibility

The change affects only requests that name a fallback type whose document type is Strict or has a config with a fingerprint, and only since 2026-11-16. Engineering can query how many requests that is before deciding.

Outputs that would change:

- A Strict fallback type starts extracting pages it dropped before. That's new data in `documents`, not a changed field.
- A fallback type with fingerprinted configs can run a layout config instead of an LLM config on a near-miss range. A layout config built for that format should usually extract it better, but not always.

## Engine change, roughly

In `fallbackConfigs`, stop choosing configs once per request. For each unclassified range, call `filterConfigurationsOnFingerprints` on that range's text with the fallback type's settings, overriding `fingerprint_mode` to `fallback_to_all`. `extractSubDocument` already builds the range's text the same way (`multi-extract.ts` L86-93), and `getLLMPortfolioDocumentRange` already calls `filterConfigurationsOnFingerprints` per range (`llm-classifier.ts` L118). With the override, the Strict branch can't throw, so no new error path is needed.

## Docs impact

- `fingerprint-mode.md`: the Fallback Type parameter section shrinks to "Sensible chooses the fallback document type's configs as if its Fingerprint Mode were Standard, whatever it's set to." Footnote 2 and the fingerprint-segmented portfolios paragraph drop the "except for the fallback type" clause. The recommendation to set the fallback type to Standard goes away.
- `portfolio.md`: the `fallback_type` row drops its Strict sentence.

## Alternatives considered

- **Keep today's rule and report the Strict skip in `errors`.** This is change 4 in [proposal-compatible.md](proposal-compatible.md). It fixes the silent drop but keeps the implicit third mode, and a catch-all that's allowed to catch nothing still needs explaining.
- **Document today's rule as an "automatic" mode.** That names the exception without removing it, which leaves more to document than "Standard".
- **Reject fingerprints on fallback configs.** That's the simplest model, but it breaks a mixed doc type acting as its own fallback, the setup the feature was built for.

## Relationship to proposal-compatible.md

This proposal replaces its change 4 (report the Strict fallback type's skipped pages in `errors`): with this proposal, those pages are extracted. It's compatible with change 6 (send documents that Strict skips to the fallback type). Under both, the fallback type would choose configs for those documents as Standard. The `fallback.reason` value `strict_fallback_type_skipped` and the `errors[].reason` value with the same name would no longer be needed.

## Questions for engineering

1. Is "Strict means skip" deliberate for the fallback type, or a side effect of reusing the standalone rule? Neither the PR nor its review discusses it.
2. Should Standard also apply when the LLM assigns a range to the fallback type directly? This proposal recommends yes.
3. How many production requests since 2026-11-16 name a fallback type that is Strict or has fingerprinted configs?

## Evidence

Runs on the docs test account, development environment, 2026-12-08, on `assets/pdfs/portfolio_fallback.pdf` with fingerprint segmentation. Page 1 is an invoice and page 3 is a bank statement, which no fingerprint matches. A fallback config `a_fp` has a fingerprint with 2 matches; one of them, "First Best Bank", is on page 3, so it passes the 50% standalone test there but can never pass portfolio segmentation.

| Run | Fallback type | Result |
| --- | --- | --- |
| [348b4c9f](https://app.sensible.so/extraction/?e=348b4c9f-49d0-403c-b778-5c2c7d5e5dfc) | Standard, `a_fp` and `b_nofp` (no fingerprint) | Pages 1 and 3 ran `b_nofp`. `a_fp` didn't run on page 3, though its fingerprint passes there |
| [bbab9c1f](https://app.sensible.so/extraction/?e=bbab9c1f-9e17-400c-b170-da2d127a509d) | Strict, `a_fp` only | Pages 1 and 3 missing from `documents`, `errors` empty |
| [d35ac50f](https://app.sensible.so/extraction/?e=d35ac50f-6d62-442a-8d7a-94536fbc364b) | Standard, `a_fp` only (control) | Pages 1 and 3 ran `a_fp` |

Sources: sensible-hq/sensible#3523 summary and review; `fallbackConfigs` and `fillUnmatchedPages` in `src/engine/multi-extract.ts`; `getLLMPortfolioDocumentRange` in `src/engine/llm-classifier.ts`; Customer A's feature request and support thread, 2026-10-30 to 2026-11-24.
