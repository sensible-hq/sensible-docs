# Gemini review, round 1

Docs PR: sensible-hq/sensible-docs#885
Engine PR: sensible-hq/sensible#3609
Round: 1
Result: fail
Reviewed commit: a1fafa4b501d
Reviewed at: 2026-12-10T20:43:19+00:00
Model: gemini-3.1-flash-lite
Rubric: draft-grade-v2
Tool calls: 0

Answer every id below in `gemini-review-round-1-response.md`: a `### <id>` heading, then `Changed:` with what you changed and the commit, or `Disagree:` with why, and the evidence. Then commit the revision, grade it with grade-draft as iteration 1, and run the next round.

## Feedback on failing questions

### round-1-information-architecture-1

Question: information architecture: Is it placed and organized in a way that's modular (for example consistent w/ information typing frameworks like DITA or Diátaxis), maintainable, and consistent with the information architecture of the rest of the docs?

> Type variables follow the same rules as anchor variables

This quote isn't verbatim in the changed pages; find the line it means.

Problem: This acknowledges the duplication rather than resolving it through better IA.

Suggested fix: Consolidate 'anchor-nuances.md' and 'type-variables.md' into a single 'Named definitions.md' page that explains how to define and reference both anchors and types.

### round-1-example-1

Question: example: Does its example or scenario show a real reader's situation and why the feature matters? If it has none, does it need none?

> The following example defines a type for amounts such as 24.000,50 and 24 000,50 once, builds it from 2 smaller named types, and uses it on 2 table columns and 2 fields.

Problem: The introductory example is overwhelming and lacks a 'Hello World' step to explain simple syntax.

Suggested fix: Before the 'Extract amounts with decimal commas' section, add a 'Basic Syntax' section with a minimal example: { 'fields': [ { 'type': 'typeDefinition', 'name': 'myDate', 'definition': { 'id': 'date' } }, { 'id': 'd', 'anchor': 'Date', 'type': { 'ref': 'myDate' } } ] }.

### round-1-gaps-1

Question: gaps: Can the reader recognize their problem in it, and get from there to their goal and a result, with no missing step and no missing concept?

> Type variables follow the same rules as [anchor variables](doc:anchor-nuances):

Problem: Rules are presented as a prose list, making it hard to find edge-case scoping behavior at a glance.

Suggested fix: Add a summary table under 'Where a type variable is visible' showing Visibility (Yes/No) for: Same Array, Conditional Branches, Sections, and Computed Fields.

Gemini didn't read the brief.

## Tool calls
