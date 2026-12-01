# Progress

Entries are in order. Only the start and resume times were recorded; the rest are untimed.

## 2026-11-30

- 4:59pm: Started. The 3:45 start was lost when the session restarted.
- First full index build: 234 files, 1,506 sections, 5 minutes. Queries on a warm index take 1.4 seconds.
- Checked fresh-worktree, edited-page, deleted-page, and no-change refreshes by hand. All behave as designed; a fresh worktree embedded nothing.
- Unit tests written. Two of my test expectations were wrong, not the code. A deliberate bug that dropped vector reuse went uncaught, so I added a test that catches it.
- Found that the published llms.txt is not the repo's generated llms.txt. The published one has 197 links against 141, adding API reference pages and changelogs. The skill reads the published one.
- Question-bank eval with bge-small: semantic 24 of 30 in the top 5, keyword 22. Excluding hidden pages helped, so they're excluded by default.
- Skill changes to update-docs-from-pr, update-existing-doc, and pipeline-for-pr step 1, with its evidence check and test.
- Agent comparison: both arms found a right page for all 18 questions. The bank is too easy to separate them, so I built a PR-history eval from 19 merged docs PRs.
- PR-history eval, bge-small: keyword beats semantic at the top 5 (0.71 against 0.55); semantic wins at the top 10; fused holds up at both.
- Paused when the usage limit was reached. Work was committed locally as a WIP commit.

## 2026-12-01

- 3:59pm: Resumed on schedule. The reboot had cleared the scratch folder, so eval reports now live in design/doc-search/eval/.
- PR-history eval on the last two models, one at a time; bge-base peaked at 2.7 GB and finished.
- Fused ranking moved into the index as the default, with semantic and keyword modes. New tests first missed two deliberate bugs; rewritten until both were caught.
- Both evals rerun on the shipped code. Kept bge-small; fused is the default.
- Skill text updated for the modes and the top-10 guidance. All suites pass.
- Wrote design.md, implementation.md, decision.md, and the eval reports. Squashed the commits and pushed the branch.
