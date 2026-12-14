# Gemini review, round 3

Docs PR: sensible-hq/sensible-docs#885
Engine PR: sensible-hq/sensible#3609
Round: 3
Result: fail
Reviewed commit: ee49afca6872
Reviewed at: 2026-12-10T20:45:15+00:00
Model: gemini-3.1-flash-lite
Rubric: draft-grade-v2
Tool calls: 0

This was the last round. Don't revise from it: Frances grades the draft next, and sees these items after she has graded.

## Feedback on failing questions

### round-3-purpose-1

Question: purpose: Does it convey, clearly and as simply as possible, the purpose of the feature or the problem it solves, in the context of the product's overall feature set?

> To use the same type on many fields, define it once as a type variable.

Problem: The text explains the action but misses the core value proposition (efficiency and consistency).

Suggested fix: Replace with: 'To maintain consistency and simplify updates across multiple fields, define shared types once as a type variable so that a single change propagates throughout your config.'

### round-3-gaps-1

Question: gaps: Can the reader recognize their problem in it, and get from there to their goal and a result, with no missing step and no missing concept?

> A reference can't take other parameters. For example, Sensible won't save or publish a config that contains {"ref": "roundedAmount", "roundTo": 0}. To vary a named type for one field, define a second named type, or write the type inline.

Problem: This crucial constraint is hidden in the middle of the 'Define and use a type variable' section, making it easy to miss during implementation.

Suggested fix: Move this paragraph to a new 'Limitations' callout box at the end of the section.

### round-3-gaps-2

Question: gaps: Can the reader recognize their problem in it, and get from there to their goal and a result, with no missing step and no missing concept?

> Sensible checks a reference only when it extracts the field that uses it, so a field that Sensible skips, for example, in a conditional branch that doesn't run, reports no error.

This quote isn't verbatim in the changed pages; find the line it means.

Problem: This is a run-on sentence that obscures the logic of execution-time validation.

Suggested fix: Replace with: 'Sensible validates references only at execution time. Consequently, if a field is skipped—for example, because it is located in a conditional branch that does not run—Sensible does not evaluate the reference and reports no error.'

Gemini didn't read the brief.

## Tool calls
