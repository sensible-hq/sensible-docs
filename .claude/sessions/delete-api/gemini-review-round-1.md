# Gemini review, round 1

Docs PR: sensible-hq/sensible-docs#880
Engine PR: sensible-hq/sensible#3535
Round: 1
Result: fail
Reviewed commit: 7c636da9b96d
Reviewed at: 2026-12-14T21:59:09+00:00
Model: gemini-3.1-flash-lite
Rubric: draft-grade-v2
Tool calls: 0

Answer every id below in `gemini-review-round-1-response.md`: a `### <id>` heading, then `Changed:` with what you changed and the commit, or `Disagree:` with why, and the evidence. Then commit the revision, grade it with grade-draft as iteration 1, and run the next round.

## Feedback on failing questions

### round-1-example-1

Question: example: Does its example or scenario show a real reader's situation and why the feature matters? If it has none, does it need none?

> Sensible turns on this endpoint per account. To turn it on for your Sensible account, contact Sensible support.

Problem: The documentation provides no practical example for the caller, which is problematic for a destructive operation.

Suggested fix: Add a cURL example block below the description: "Example request: curl --location --request DELETE 'https://api.sensible.so/v0/extractions/<ID>' --header 'Authorization: Bearer <API_KEY>'"

### round-1-gaps-1

Question: gaps: Can the reader recognize their problem in it, and get from there to their goal and a result, with no missing step and no missing concept?

> Sensible doesn't delete a spreadsheet it generated from this extraction together with other extractions, but it stops serving that spreadsheet.

Problem: The reader might incorrectly assume that re-processing the same files would make these spreadsheets available again.

Suggested fix: Append to the sentence: 'Combined spreadsheets cannot be recovered even if new extractions with the same IDs are processed.'

## Disagreements with the brief

### round-1-brief-1

> The brief for openapi_extraction.json

Why: The brief assumes that a simple reference update is sufficient for this engine change, but the destructive nature of the DELETE endpoint warrants higher-level guidance on data retention which the brief failed to mandate.

## Tool calls
