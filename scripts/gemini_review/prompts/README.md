# Gemini review prompts

Everything `review.py` sends Gemini besides the seed pack. Edit the text here, not in the script. `$name` placeholders are filled by `review.py`, and an unfilled one is an error.

| File | Sent | Placeholders |
| --- | --- | --- |
| `system.md` | as the system instruction on every call | none |
| `task.md` | as the first message of a round, followed by the brief paths and the seed pack | `$docs_pr`, `$engine_pr`, `$later_round`, `$max_tool_calls` |
| `later-round.md` | inside `task.md` from round 2 on | `$round`, `$previous_round` |
| `nudge.md` | once, when a changed page has a brief and Gemini writes its case without reading it | `$briefs` |
| `grade.md` | after the investigation, asking for the graded JSON | `$threshold` |
| `schema-retry.md` | once, when the graded reply doesn't match the schema, or a quote isn't verbatim or a goal proposes wording | `$errors` |
| `call-limit.md` | as the tool result once the round's tool-call limit is reached | `$max_tool_calls` |
| `tools.json` | the read-only tools Gemini may call; their names must match `TOOLS` in `review.py` | none |
| `response-schema.json` | the graded reply's schema: each feedback item's `quote`, `problem`, and `goal`, what a fix must achieve, with no wording; `review.py` fills the question key's `enum` from the rubric | none |
