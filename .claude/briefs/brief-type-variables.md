---
page: type-variables
doc-path: docs/Senseml reference/concepts/type-variables.md
page-type: concept
last-updated: 2026-12-10
---

# User brief: Type variables

## Who is reading this page

- **Role:** a developer or solutions engineer who maintains SenseML configs, often large ones with many fields that format numbers, currencies, or dates the same way.
- **How they arrive:** from the [Types](doc:types) page, from the [Anchor variables](doc:anchor-nuances) page, or searching for how to reuse a type, a compose type, or a "type variable".
- **Subscription / setup context:** has a Sensible account and edits configs in the SenseML editor or through the API.
- **Vocabulary they use:** "reuse a type", "define it once", "variable", "the same compose on every field", "European number format", "comma as decimal separator".
- **What they already know:** fields, types, the Compose and Replace types, and usually named anchors (`anchorDefinition`).
- **What they don't know yet:** that types can be named and reused, where a definition is visible (order, conditionals, sections, computed fields), and what happens when a reference is wrong.

## What they're trying to do

Stop copying the same type, often a multi-step compose type, onto many fields, so that a fix to the type is one edit instead of one edit per field.

## Questions they expect this page to answer

- How do I define a type once and use it on many fields?
- Where can I use a named type: fields, table columns, list properties, LLM queries, computed fields?
- Can one named type build on another, for example a compose that reuses smaller pieces?
- Can I add a parameter to a named type where I use it, such as a different rounding?
- Does the definition have to come before the fields that use it? Do sections and computed fields see it?
- What do I see when I misspell a name or two definitions refer to each other?

## What belongs on this page

- A short concept intro framed around the real need: a config that repeated one compose type on 19 fields.
- The `typeDefinition` syntax and the `{"ref": ...}` syntax, with one worked example built from reusable pieces.
- Where a ref can go, as a list.
- Scoping rules, stated as the same rules as anchor variables, with the differences called out: order, conditionals, sections, `addComputedFields`.
- The no-extra-keys rule for a ref, and what to do instead.
- Errors: undefined name, cycle, and that a skipped field reports nothing.

## What does NOT belong here

- Full parameter reference for each type — that's on [Types](doc:types).
- Every per-method error placement from the engine PR (queryGroup, classifyAndQuery, cellRows `requiredFields`) beyond one sentence — too deep for most readers; summarize that the field returns null with a configuration error.
- Engine internals such as the 1,000-lookup limit's implementation.

## Sources

- PR context: sensible-hq/sensible#3609
- Notion product feedback page "Type Variables": https://app.notion.com/p/24dc7dd497888052805adeeb370de4f1

## Research

Research for sensible-hq/sensible#3609, "Let configs define a type once and refer to it by name", merged into `main` on 2026-12-04.

### Customer need

A Sensible customer, Customer A, whose config used one compose type (strip spaces, then `number`) on 19 fields. When Customer A reported that a decimal comma was read wrong, fixing it meant adding the same `replace` step to all 19 fields. Sensible's product feedback page says this "happens somewhat regularly" for large configs. Sources: [Notion: Type Variables](https://app.notion.com/p/24dc7dd497888052805adeeb370de4f1), [PR body](https://github.com/sensible-hq/sensible/pull/3609).

### Real-world use case

A config extracts prices and amounts from European-format documents, where `92,59` means 92.59 and spaces separate thousands. The author defines a `euAmount` compose type once (strip spaces, turn a trailing `,dd` into `.dd`, then `number`) and refers to it from every amount field and table column. When a new number format appears, they edit the one definition. Cited from the PR body and the PR's `extractors/sensible/named_types` extractor, which reads `24.000,50` and `24 000,50` as 24000.5.

### Problem it solves

Without named types, every field that needs the same non-trivial type carries its own copy. Copies drift, and a fix to the format means finding and editing every copy, which is slow and easy to get partly wrong.

### What it does

A `typeDefinition` entry in a `fields` list gives a type a name. `{"ref": "<name>"}` then stands for that type anywhere SenseML accepts a type: a field's type, a table column, a list property, an LLM query, a computed or cell field, `typeFilters`, inside `compose` or `any`, or inside another definition. Definitions follow the same visibility rules as anchor variables, and a bad reference is a configuration error on the field that reads it.

### UI changes

None. No `sensible-hq/sensible-app` code, PR, or issue mentions `typeDefinition` or named types. The SenseML editor validates against the engine's published `configuration.schema.json` (`src/utils/Config.ts` in the app), so it accepts the new syntax once the schema ships, without a UI PR (inferred). The app's open "Backend sync" PR, sensible-hq/sensible-app#1812, updated at the engine merge, syncs engine types and only touches the same area. The feature is config-only, so the docs have no screenshots to show.

### Related engine PRs

- sensible-hq/sensible#3606, closed: the WIP first version of this PR. No effect on the docs.
- sensible-hq/sensible#3602, merged 2026-12-04: makes `intersection` anchors accept named anchors. It doesn't change named types, but it is a named-anchor fix that landed the same day.
- sensible-hq/sensible#3471, open: adds an `addressComponents` type. Once it merges, that type can be named like any other; no change to named-type behavior.
- No open or recently merged engine PR changes how named types resolve or are scoped.

### Sources that came up empty

- Slack: "typeDefinition" and "named types" found only GitHub notifications for sensible-hq/sensible#3606 and #3609; no customer or support thread.
- Notion: "named types typeDefinition SenseML" found nothing relevant; "reuse type across fields comma decimal number compose" found the Type Variables page.
- GitHub issues in `sensible-hq/sensible` and `sensible-hq/sensible-app`: none for "named types", "typeDefinition", or "same type on many fields".
