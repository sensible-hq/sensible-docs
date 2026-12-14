# Gemini review, round 3

Docs PR: sensible-hq/sensible-docs#880
Engine PR: sensible-hq/sensible#3535
Round: 3
Result: fail
Reviewed commit: b82139e82b21
Reviewed at: 2026-12-14T22:01:23+00:00
Model: gemini-3.1-flash-lite
Rubric: draft-grade-v2
Tool calls: 0

This was the last round. Don't revise from it: Frances grades the draft next, and sees these items after she has graded.

## Feedback on failing questions

### round-3-example-1

Question: example: Does its example or scenario show a real reader's situation and why the feature matters? If it has none, does it need none?

> Sensible turns on this endpoint per account. To turn it on for your Sensible account, contact Sensible support.

Problem: Destructive operations like deletion should have a clear, copy-pastable example to minimize the risk of executing the command with an incorrect ID.

Suggested fix: Add a code block after the description: '```curl\ncurl --location --request DELETE \'https://api.sensible.so/v0/extractions/<ID>\' \\ --header \'Authorization: Bearer <API_KEY>\'\n```'

### round-3-gaps-1

Question: gaps: Can the reader recognize their problem in it, and get from there to their goal and a result, with no missing step and no missing concept?

> Sensible turns on this endpoint per account. To turn it on for your Sensible account, contact Sensible support.

Problem: Users may want to know if there's a self-service way to manage this or if Support is the sole path.

Suggested fix: Change to: 'Sensible turns on this endpoint per account. To enable this feature for your account, contact Sensible support or use the Sensible CLI command `sensible accounts extraction-deletion <account-id> --enable`.'

Gemini didn't read the brief.

## Tool calls
