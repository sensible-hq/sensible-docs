# Agent comparison: grep and the page index, with and without doc search

Run 2026-11-30. Two Sonnet subagents answered the same 18 bank questions (b01 to b15, e01, e02, e06), naming
up to 3 pages each, best first. One could use grep, glob, read, and `llms.txt`. The other could also use
`scripts/doc_search/search.sh`. Neither could read the answer key. Scored against `questions.yaml`.

| Arm | Right page among its 3 | Right page first | Tool calls |
|---|---|---|---|
| Grep and llms.txt | 18 of 18 | 15 of 18 | 4 |
| With doc search too | 18 of 18 | 17 of 18 | 4 |

The grep arm answered almost entirely from `llms.txt`. These questions are page-level, and the page index's
one-line descriptions match them, so this set can't separate the two arms. Doc search ran in the
semantic-only mode then; the fused default didn't exist yet.
