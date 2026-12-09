# effort-report checklist

Claude Code session name: effort-report
Claude Code session ID: ebf917e4-4fcf-45b5-aec7-200c83439a78
Started: 2026-12-02

## Context

- Goal: measure Frances's effort per docs PR, from the first prompt to post-merge edits, and show it to her after each docs update so she can check it against her experience.
- Builds on the docs PR metrics (#848, #850), which count committed revisions only.
- Frances approved the approach and left the design calls to Claude.

## Tasks

- [x] Script `scripts/docs_pr_metrics/effort.py`: prompts, comments, hand commits, post-merge edits
- [x] Live runs on #857 and #867, questions tuned on #857
- [x] Tests: `scripts/docs_pr_metrics/test/test_effort.py`, with mutation checks on attribution, the Claude-reply filter, the unrelated exclusion, and the typed-turn filter; `docs_pr_metrics` tests added to the `Test scripts` workflow
- [x] Skill `effort-report`; `close-docs-pr` points to it in its report
- [x] Design doc
- [x] PR
- [x] Step 9 of `pipeline-for-pr`, with its evidence spec; checked against a synthetic checklist
- [x] Claim coverage per PR; extract-testable-claims always saves the claims list
- [x] Reports on the last two weeks' docs PRs; fixed double-counted ReadMe edits and external/v0 merges
- [x] Size each PR by published words changed; ratios in both views
- [x] Docs bot token script and setup steps (`scripts/bot/`)
- [ ] Frances registers and installs the docs bot app
- [ ] Switch PR creation and comments in skills to `scripts/bot/gh-bot`
- [x] Tooling PRs: size in lines without generated files, rework from follow-ups, no claim coverage; close-docs-pr tooling path
- [x] Fixed: follow-up PRs with Claude's trailer were skipped as Claude's direct commits (from #872)
- [ ] Rerun #857 after 2026-12-08, when its post-merge window closes, and get Frances's check
- [ ] After about 5 checks, compare the "more" and "less" answers with what the report counts
