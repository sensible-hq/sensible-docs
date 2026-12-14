# Gemini review, round 2

Docs PR: sensible-hq/sensible-docs#885
Engine PR: sensible-hq/sensible#3609
Round: 2
Result: fail
Reviewed commit: 70ded3d59234
Reviewed at: 2026-12-10T20:44:33+00:00
Model: gemini-3.1-flash-lite
Rubric: draft-grade-v2
Tool calls: 0

Answer every id below in `gemini-review-round-2-response.md`: a `### <id>` heading, then `Changed:` with what you changed and the commit, or `Disagree:` with why, and the evidence. Then commit the revision, grade it with grade-draft as iteration 2, and run the next round.

## Feedback on failing questions

### round-2-gaps-1

Question: gaps: Can the reader recognize their problem in it, and get from there to their goal and a result, with no missing step and no missing concept?

> ConfigurationError: Undefined named type euAmont

Problem: Typo in error example ('euAmont' missing 'u').

Suggested fix: Change to 'ConfigurationError: Undefined named type euAmount'.

### round-2-gaps-2

Question: gaps: Can the reader recognize their problem in it, and get from there to their goal and a result, with no missing step and no missing concept?

> Sensible checks a reference only when it extracts the field that uses it. So a field that Sensible skips, for example, in a conditional branch that doesn't run, reports no error, and Sensible doesn't check names when you save a config.

Problem: The logic is circular and confusing regarding when checking occurs.

Suggested fix: Replace with: 'Sensible does not check names when you save a config. Sensible checks a reference only when it extracts the field that uses it. Therefore, if Sensible skips a field (for example, in a conditional branch that doesn't run), it reports no error.'

Gemini didn't read the brief.

## Tool calls
