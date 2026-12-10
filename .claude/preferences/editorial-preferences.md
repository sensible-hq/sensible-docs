# Editorial Preferences

This file captures Frances's editorial judgment — corrections made to Claude's doc drafts and the reasoning behind them. The `update-existing-doc` skill reads this file to avoid repeating the same mistakes.

---

## Parameter descriptions

**Copy existing wording precisely when a parameter is already documented elsewhere.** <!-- rule: sensible-copy-sibling-wording -->
When a parameter appears in another SenseML method's docs and the underlying implementation is the same, copy the description verbatim. Only drop clauses that are structurally specific to the other method's context (for example, a conditional "If you use the Width or Height parameters..." that doesn't apply). Do not paraphrase, tighten, or rewrite. If the existing wording breaks a house style rule, fix it on both pages so they still match.

*Why:* Rewriting introduces subtle differences that require correction.

*Example:* `percentOverlapX` / `percentOverlapY` already documented in `intersection.md` with confirmed shared implementation (`getLinesInRegion` in `method-helpers.ts`). Required two interruptions to get Claude to stop paraphrasing. (2026-06, branch `region`)

---

## Examples

**Evaluate updating existing examples before authoring new ones**
When a PR adds a new capability to an existing method, check existing examples to see if the new capacity can be incorporated to create a good combined example. if not, create a new example.



**Use realistic, meaningful example data.** <!-- rule: sensible-realistic-example-data -->
Pick example data that illustrates *why* the feature is useful. A computation that converts sales figures from millions to copies, or derives a boolean flag, is more instructive than `Widget/Gadget` or generic placeholder rows. The example data should help the reader grasp the use case, not just confirm the config runs.

---

## Framing new features

**Scenario-first, not mechanism-first.** <!-- rule: sensible-scenario-first -->
Lead with what the user experiences or what Sensible does, then explain how to configure it. The user's mental model starts with their problem, not the implementation.

- **Preferred:** "If your email attachments include single files containing multiple documents (portfolios) Sensible can segment the file and extract each sub-document separately."
- **Avoid:** "You can configure an attachment spec to use portfolio extraction, where Sensible treats a single attachment as a multi-document file."

**Compare to other Sensible features if the user can choose between them.** <!-- rule: sensible-compare-only-with-choice -->
Include comparisons only when the reader has an active choice between alternate approaches to the same problem, and indicate examples of when to choose one over the other, or pros and cons.

---

## Information architecture

**Integrate new features into existing explanatory sections rather than creating new headings.** <!-- rule: sensible-integrate-before-heading -->
When a PR adds a secondary capability (for example, portfolio support for email processors), add it as a numbered item in an existing list or explanatory section rather than a new `###` heading. Reserve new sections for content with enough substance — 3+ distinct concepts, a full parameter table, or a code example — to stand alone.

**In a table of options the reader chooses from, list only options they can choose.** <!-- rule: sensible-no-table-for-unconfigurable -->
A table of options implies the reader can pick any row, so leave out values Sensible uses internally that the reader can't select. Example: the model table in `llm-models.md` lists only the models a reader gets by choosing a provider and mode, not models Sensible uses behind the scenes. A table that describes fixed behavior, such as which definitions a field can see, is fine: it doesn't offer a choice.

**Don't create a section just to hold a single concept.**
If new content is 1–3 sentences that extends an existing topic, work it into the existing section rather than creating a new heading.

---

## Changelog entries

<!-- rule: sensible-image-syntax --> <!-- rule: sensible-scenario-first -->

**When a change affects both the app UI and the API, lead with the UI.** <!-- rule: sensible-changelog-ui-first -->
Describe the app experience first, then reference the API as a secondary option: "You can use the same filtering option in the [List extractions](ref:list-extractions) endpoint by passing…". Don't lead with the API parameter.

**Include a screenshot for UI changes.**
If the change is visible in the Sensible app, include an image. Use JSX `<Image>` format per the changelog style guide. Don't omit images just because you don't have the URL — flag to the user that a screenshot is needed.

**Use the correct tab name: "Extraction history".** <!-- rule: sensible-ui-names -->
The tab that lists past extractions is called **Extraction history**, not "Extractions history" or "Extractions tab".

**Focus on new capability, not removed friction.** <!-- rule: sensible-capability-not-friction -->
Don't mention that a warning or limitation previously existed. Describe what the user can now do.

---

## Log

### 2026-02 — cell-rows: consolidate examples (branch `fe_cellrows_customcomputationgroup_docs`)

<!-- rule: sensible-example-per-scenario --> <!-- rule: sensible-realistic-example-data -->

**What Claude did:** Created two separate examples — "Basic example" (plain cell extraction) and "Custom computation group in cellRows" (customComputationGroup usage). Each had its own config, example document reference, and full output (~20 rows).

**What Frances did:** Consolidated into a single example using a bestselling-books dataset. The example demonstrates `customComputationGroup` by converting raw sales values (stored in millions) to actual copy counts and flagging titles with >50M copies sold. Truncated output to 2 rows + `"..."`.

**Why:** Two examples force the reader to mentally compare configs. A single well-chosen example that showcases the new feature teaches both the basic pattern and the advanced usage in one pass. Full output adds length without adding comprehension.

---

### 2026-02 — email extraction: portfolio framing (branch `fe_email_portfolio_docs`)

<!-- rule: sensible-no-table-for-unconfigurable --> <!-- rule: sensible-scenario-first -->

**What Claude did:** Led with mechanism — "Optionally, you can configure an attachment spec to use portfolio extraction, where Sensible treats a single attachment as a multi-document file and segments it into multiple document types."

**What Frances did:** Reframed to scenario-first — "Optionally, Sensible can treat an attachment as a portfolio — a single file containing multiple documents — and extract each one separately."

**Why:** The scenario-first version meets the reader where they are: they're thinking about their documents, not configuration options.

---

**What Claude did:** Added a table of attachment filter criteria (All attachments / File type / Position / Combined) under the portfolio bullet.

**What Frances did:** Removed the table entirely.

**Why:** These filter criteria aren't configurable by the user via API — they're communicated to Sensible when setting up a processor. A reference table implies the user controls them directly, which is misleading.

---
