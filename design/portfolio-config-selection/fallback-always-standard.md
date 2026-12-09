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

The rule is the standalone Standard rule for the case where no fingerprint passes, applied without running the test. It fits the customer it was built for, Customer A. Their bank statement doc type had 8 layout configs with fingerprints and 1 LLM config without one, and they asked for a fallback that each of their existing doc types would use if no fingerprints matched. In the end, Sensible set up a separate catch-all doc type for them to use as the fallback, and they reported the fallback working in a development environment. No message names the doc type their requests put in `fallback_type`.

## Why change it

1. **Strict fails silently.** A Strict fallback type extracts no unclassified pages and reports nothing. Every other Strict skip is visible: a standalone extraction returns a 400, and an LLM portfolio adds an `errors` entry. A catch-all that silently catches nothing defeats the reason to name one.
2. **The fallback type gets an implicit third mode.** Everywhere else, Fingerprint Mode means "test the fingerprints, then apply the mode to the result." For the fallback type, Standard means "don't test", and Strict means "drop everything". The docs have to explain this exception separately, next to the rule that fingerprint segmentation ignores Fingerprint Mode for every other document type. Today's draft of `fingerprint-mode.md` (sensible-docs#868) needs a footnote, a paragraph, and a recommendation to get this across.
3. **LLM mode never tests the fallback type's fingerprints.** In fingerprint segmentation, skipping the test is defensible: a page reaches the fallback only after every fingerprint, the fallback type's included, has failed on it. In LLM segmentation, nothing has tested any fingerprint on a range the LLM labeled `unknown`, so the shortcut skips a test that never ran.

## What changes

### Fingerprint segmentation

| On a page range no fingerprint matched | Today | Always Standard |
| --- | --- | --- |
| No fingerprint passes, some configs have none (set to Standard) | Runs the configs without fingerprints | Same |
| No fingerprint passes, every config has one (set to Standard) | Runs all configs | Same |
| No config has a fingerprint (set to Standard) | Runs all configs | Same |
| A config's fingerprint passes (50% or more of its matches) (set to Standard) | Ignores the pass and runs the configs without fingerprints | Runs the configs whose fingerprints pass |
| Fallback type set to Strict | Extracts nothing, reports nothing | The setting has no effect, so the range runs as Standard |

The first three rows are the common case, a catch-all doc type of LLM configs without fingerprints, and nothing changes there. Only fallback types with a fingerprinted config, or with Strict set, behave differently.

Row 4 matches standalone extraction. In fingerprint segmentation it only happens on a near miss: a fingerprint that passes 50% of its matches across the range but doesn't match all of a test's matches on one page.

### LLM segmentation

In LLM segmentation, Sensible offers the fallback type to the LLM as one of the classes. So a range can reach the fallback type in two ways: the LLM labels it `unknown`, or the LLM assigns it to the fallback type based on the fallback type's description. Runs `b5c72ab3` and `a8ca842d` below show both.

| How the range reaches the fallback type | Fallback configs | Today | Always Standard |
| --- | --- | --- | --- |
| The LLM labels it `unknown` | No fingerprint passes (set to Standard) | Runs the configs without fingerprints, or all configs if every config has one | Same |
| The LLM labels it `unknown` | A config's fingerprint passes (set to Standard) | Ignores the pass, though no fingerprint ran on the range before | Runs the configs whose fingerprints pass |
| The LLM labels it `unknown` | Fallback type set to Strict | Extracts nothing, reports nothing | Runs as Standard |
| The LLM assigns it to the fallback type based on the fallback type's description | Fallback type set to Standard | Tests the fingerprints, then applies Standard, like any other document type | Same |
| The LLM assigns it to the fallback type based on the fallback type's description | Fallback type set to Strict, no fingerprint passes | Skips the range and reports it in `errors` | Runs as Standard |

Row 2 is the normal case in LLM segmentation, not a near miss: nothing tested any fingerprint on an `unknown` range, so today's rule skips the only test the range gets (run `b5c72ab3` below). Row 3 comes from reading the code, not from a run: with a Strict fallback type, the LLM path gets no fallback configs and drops `unknown` ranges without an `errors` entry, the same as fingerprint segmentation.

Rows 4 and 5 are the ranges the LLM assigns to the fallback type itself. Today they follow the fallback type's own Fingerprint Mode, like any other document type. Recommendation: apply Standard there too, so "Fingerprint Mode doesn't apply to the fallback document type" holds without an exception. The other choice keeps the fallback type a normal class for those ranges. That's defensible, but it brings back a rule the docs have to explain: Strict applies to the fallback type's pages only when the LLM picked it on purpose.

Out of scope: when the LLM assigns a range to another document type that skips it in Strict, today the range is reported in `errors`, and the fallback type doesn't pick it up. This proposal doesn't change that. Change 6 in [proposal-compatible.md](proposal-compatible.md) would.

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

## What we lose

### The case for today's rule

Today's rule serves a mixed document type that acts as its own fallback: layout configs with fingerprints for known formats, plus an LLM config without a fingerprint for everything else. Customer A asked for exactly that.

In fingerprint segmentation, a page reaches the fallback only after every layout config's fingerprint has failed the strict portfolio test, which needs every match on one page. Today's rule accepts that verdict and runs only the configs without fingerprints, so anything that isn't a known format goes to the LLM config.

Standard would re-test the same fingerprints with the looser standalone rule, which passes at 50% of a fingerprint's matches across the range. Documents of one kind share a lot of vocabulary. Bank statements, for example, all have "statement period" and "opening balance". So a near miss is plausible. When a fingerprint passes, only the passing configs run, and the LLM config is skipped instead of being outscored. An unknown format could be extracted by a layout config built for a different one, which is what the fallback was meant to prevent.

### Why we shouldn't keep it for that case

- **No one is known to use it.** Customer A asked for a mixed doc type as its own fallback, but Sensible set them up with a separate catch-all doc type instead. No message confirms which doc type their requests name as the fallback, so their account needs checking. Question 3 below asks engineering to confirm that no production request names a fallback type with fingerprinted configs.
- **The same guarantee is available without it.** A dedicated catch-all doc type whose configs have no fingerprints gets the LLM config on every unclassified range, under today's rule and under this proposal alike. That's what the docs already recommend for a fallback type.
- **The cost lands on every user.** Keeping the rule keeps an exception to Fingerprint Mode, which every reader of the fingerprint docs has to learn, to protect one setup that nobody is known to run.
- **The near-miss risk isn't new.** The same mixed doc type has the same risk in a standalone extraction today, and Standard is the behavior customers already accept there.
- **The argument doesn't hold for LLM segmentation.** No fingerprint ran on a range the LLM labeled `unknown`, so there's no verdict to respect, and today's rule skips even a fingerprint that fully passes (run `b5c72ab3` below).

If a customer needs the guarantee later, an explicit opt-in on the request would serve them without making the rule implicit for everyone.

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

## Test results

All runs are on the docs test account (`SENSIBLE_TEST_API_KEY`), development environment, 2026-12-08, on [`assets/pdfs/portfolio_fallback.pdf`](https://raw.githubusercontent.com/sensible-hq/sensible-docs/v0/assets/pdfs/portfolio_fallback.pdf): page 1 is an invoice, page 2 an auto insurance quote, page 3 a bank statement, and page 4 a loss run. In every portfolio run, one document type's fingerprint finds the quote, another's finds the loss run, and nothing matches pages 1 and 3. The extraction links open in the Sensible app when you're signed in to the test account. Page numbers below are 1-based.

The fallback configs used:

- `b_nofp` has no fingerprint.
- `a_fp` has a fingerprint with 2 matches. One of them, "First Best Bank", is on page 3, so it passes the 50% standalone test there, but it can never pass a portfolio page test, which needs every match.
- `a_full_fp` has a fingerprint with 1 match, "First Best Bank", so it passes on page 3 under any rule.

### The fallback type skips the fingerprint test, so it doesn't behave like a standalone extraction

| Run | Setup | Result |
| --- | --- | --- |
| [348b4c9f](https://app.sensible.so/extraction/?e=348b4c9f-49d0-403c-b778-5c2c7d5e5dfc) | Fingerprint portfolio. Fallback type Standard, with `a_fp` and `b_nofp` | Pages 1 and 3 ran `b_nofp`. `a_fp` didn't run on page 3, though its fingerprint passes there |
| [9183ce22](https://app.sensible.so/extraction/?e=9183ce22-ca15-49f5-bee8-5458ee6c7368) | Control: the same two configs in a standalone extraction of the same file | `a_fp` ran (`fingerprints_present: 1` of 2) and won. `b_nofp` was skipped: it's in `classification_summary` with no score |

Same configs, same Fingerprint Mode, opposite choice. This is the difference the proposal removes.

### In LLM segmentation, even a fingerprint that fully passes is ignored

| Run | Setup | Result |
| --- | --- | --- |
| [b5c72ab3](https://app.sensible.so/extraction/?e=b5c72ab3-815b-4073-992b-d28c67d47def) | LLM portfolio. Fallback type Standard, with `a_full_fp` and `b_nofp`, and a description (medical lab results) that matches no page | Pages 1 and 3 ran `b_nofp`. `a_full_fp` didn't run on page 3, though all of its matches are there |
| [a8ca842d](https://app.sensible.so/extraction/?e=a8ca842d-f398-4017-893c-af2312349626) | Control: the same configs, but the fallback type's description (a bank statement) matches page 3 | Page 3 ran `a_full_fp` only. Page 1 ran `b_nofp` |

The two runs differ only in the fallback type's description. With a description that matches nothing, the LLM labeled page 3 `unknown`, and the fallback ran `b_nofp` without testing any fingerprint. With a description that matches page 3, the LLM assigned page 3 to the fallback type, Sensible tested the fingerprints as for any other document type, and `a_full_fp` won. So the same page gets a different config depending on which of the two paths it takes.

### A Strict fallback type drops pages silently, unlike every other Strict skip

| Run | Setup | Result |
| --- | --- | --- |
| [bbab9c1f](https://app.sensible.so/extraction/?e=bbab9c1f-9e17-400c-b170-da2d127a509d) | Fingerprint portfolio. Fallback type **Strict**, with `a_fp` only | `documents` has only pages 2 and 4. Pages 1 and 3 are missing, and `errors` is empty |
| [d35ac50f](https://app.sensible.so/extraction/?e=d35ac50f-6d62-442a-8d7a-94536fbc364b) | Control: the same fallback type set to Standard | Pages 1 and 3 ran `a_fp`, so the config itself works |
| [be8633ca](https://app.sensible.so/extraction/?e=be8633ca-ed88-4f29-90d2-245c3fcf2a63) | Standalone extraction, Strict, one config whose fingerprint never passes | `status: FAILED`, `error: "No fingerprints match for this PDF and fingerprint_mode is set to strict"` |
| [daae6647](https://app.sensible.so/extraction/?e=daae6647-f582-4950-82cb-dda36699a0d5) | LLM portfolio, a Strict doc type for the quote whose fingerprint never passes, no fallback type | The quote is skipped and reported: `errors` has `documentType`, the page range, and the same Strict message |

Strict is visible in a standalone extraction and in an LLM portfolio. On the fallback type, it isn't.

Sources: sensible-hq/sensible#3523 summary and review; `fallbackConfigs` and `fillUnmatchedPages` in `src/engine/multi-extract.ts`; `getLLMPortfolioDocumentRange` in `src/engine/llm-classifier.ts`; Customer A's feature request and support thread, 2026-10-30 to 2026-11-24.
