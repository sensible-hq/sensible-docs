# docs-bot checklist

Claude Code session name: effort-report
Claude Code session ID: ebf917e4-4fcf-45b5-aec7-200c83439a78
Started: 2026-12-02

## Context

- Goal: Claude opens docs PRs and posts comments as a GitHub App, so Frances can review its PRs and her account holds only what she wrote.
- Frances is a repo admin on sensible-docs, not an org owner, so the app is registered under her account with repository permissions only.

## Tasks

- [x] Token script and `gh-bot` wrapper (#870)
- [x] `create_app.py`: register the app with GitHub's manifest flow
- [x] Skills and CLAUDE.md: PRs, comments, and issues in sensible-docs through `gh-bot`
- [x] Frances runs `create_app.py` and installs the app on sensible-docs
- [x] Check: `gh-bot api repos/sensible-hq/sensible-docs` works, and this branch's PR opens as the bot
- [x] Claude's commits authored by the bot (settings env); effort report reads the author
- [ ] Effort report: confirm Claude's comments no longer appear under Frances's login
