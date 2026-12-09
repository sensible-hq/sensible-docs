# update-skill checklist

Claude Code session name: update-skill
Claude Code session ID: 8010802d-af68-4fa6-af5a-bc60da14fb82 (the December update; the September session that started the branch isn't on disk any more)
Started: 2026-09-08. Updated: 2026-12-09.

---

- [x] December update (PR #712)
  - [x] Merge `origin/v0` (299 commits behind) and resolve conflicts: keep v0's Vale CLI, Jev judge, worktree, and bot steps; drop the PR's `mcp__vale__check_file` steps and the `.claude/active-session` change
  - [x] Required reads in all three drafting skills: every file in `.claude/style-guide/` plus `editorial-preferences.md`, per CLAUDE.md's full style pass; apply `revise-doc-style` before committing
  - [x] Brief naming `.claude/briefs/brief-<slug>.md` in the README and all three skills
  - [x] Keep "Fetch the PR and any related PRs" and "Identify affected docs" as steps 1 and 2 of `update-docs-from-pr`; replace step-number references with heading text (registry quotes, `design/docs-test-skill/CONCEPT.md`, `description.md`)
  - [x] Register the skills as carriers of `sensible-full-style-pass`; add routing requests for `categorize-pr`
  - [x] `categorize-pr`: real label names, repo variables, honest description

- [x] Make docs-from-PR skills more deterministic
  - [x] `update-docs-from-pr`: separate style guide loading into its own numbered gate step (Step 3); add `writing-rules.md`, `glossary.md`; renumber downstream steps
  - [x] `update-existing-doc`: add `writing-rules.md`, `glossary.md`; add missing vale check step (Step 5); add `mcp__vale__check_file` to allowed-tools (superseded in December: v0 runs Vale from the CLI, and the reads are now the whole folder)
  - [x] `create-new-doc`: add `writing-rules.md`, `glossary.md`, `editorial-preferences.md`; add missing vale check step (Step 5); add `mcp__vale__check_file` to allowed-tools (superseded in December, as above)
  - [x] All three: add `Bash(git worktree:*)` to allowed-tools

- [x] Break categorization logic out of the changelog skill into a standalone `categorize-pr` skill
  - Dropped 2026-12-09: Frances is building PR categorization and labeling separately, so this PR no longer adds `categorize-pr`.
  - Done as a standalone skill that reads the shared rules file; `fetch-release-prs.md` still annotates from the rules file directly rather than calling the skill
  - Categorization rules live in `.claude/skills/changelog/references/categorization-rules.md`
  - Current usage is in `fetch-release-prs.md` Step 3 (annotation step)
  - New skill: takes a PR number + repo, returns `document / investigate / skip` with reason
  - Update `fetch-release-prs.md` to call the new skill instead of inlining the rules

- [ ] Build `scan-for-docs-needed` skill/automation
  - Trigger: scan `sensible-hq/sensible` for merged PRs that need docs
  - Signal 1: PR has `docs_needed` label
  - Signal 2: PR is categorized as `document` by the `categorize-pr` skill
  - Needs a cursor to track last-scanned PR so it doesn't reprocess
  - Output: list of PR numbers that need docs work

- [ ] Wire auto-scanner to docs drafting — **GH Actions based, not locally dependent**
  - Trigger options (both use GH Actions):
    - **Label trigger**: action fires when `docs_needed` label is applied to a PR in sensible-hq/sensible
    - **Scheduled scan**: cron action runs on a schedule, queries sensible-hq/sensible for recently merged PRs, runs categorization, drafts for any `document` results
  - **OPEN: How does Claude get invoked from the action?**
    - Claude API directly in the action (using Anthropic SDK) — possible but loses the full Claude Code skill environment (vale MCP, file access, etc.)
    - Claude Code CLI in the action — possible if runner has Claude Code installed and ANTHROPIC_API_KEY secret
    - Hybrid: action detects the PR and opens a GitHub issue in sensible-docs as a work queue; you (or another action) picks it up and runs the skill locally
  - **OPEN: How does the action open the docs PR?** It needs write access to sensible-hq/sensible-docs (separate repo — needs cross-repo token or a bot account)

- [x] Add user brief as the first step in all docs-drafting skills
  - `.claude/briefs/brief-<slug>.md` — central store, slug = doc filename without extension
  - Brief is Step 3 in all three skills (after identifying affected docs, before style guide reads)
  - In-PR approach: brief committed alongside doc changes, reviewed in GitHub
  - Sources: PR body/diff + GitHub issues (both repos) + existing page + adjacent pages
  - `gh issue list` added to allowed-tools in all three skills
  - Primary readers are CSEs and CS agents (noted but not baked into template — let real briefs inform it)
