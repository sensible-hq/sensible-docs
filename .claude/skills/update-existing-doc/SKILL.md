---
name: update-existing-doc
description: 'Given a sensible-hq/sensible PR number, update existing sensible-docs pages to reflect changes to existing features, parameters, or behaviors — then open a PR. Use this skill when the request pairs an engine PR with an existing docs page, or says the PR only affects existing docs (no new pages needed). If the request doesn''t say the PR only changes existing features, use update-docs-from-pr. To restyle a page without a PR, use revise-doc-style.'
argument-hint: <pr-number> [hints about affected doc areas or related PRs]
disable-model-invocation: true
allowed-tools: Bash(gh pr view:*), Bash(gh pr diff:*), Bash(gh pr create:*), Bash("$DOCS_DIR/scripts/bot/gh-bot":*), Bash(/home/franc/GitHub/sensible-docs/scripts/bot/gh-bot:*), Bash(git checkout:*), Bash(git worktree:*), Bash(git -C:*), Bash(git add:*), Bash(git commit:*), Bash(git push:*), Bash(vale:*), Bash(python3 scripts/style/judge.py:*), Read, Glob, Grep, Edit, Write
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`, `$APP_REPO`, `$SOURCE_LABELS`. See `.claude/repos.md`.

You are updating existing sensible-docs pages based on a pull request from the sensible-hq/sensible engine repo. Your job is to make targeted, accurate edits — not to rewrite working content.

Parse **$ARGUMENTS** as follows:
- **First token**: the PR number to analyze
- **Remaining text** (optional): hints about which doc areas are affected, or related PRs to read

## Step 1 — Fetch the PR and any related PRs

Run in parallel:
```
gh pr view <pr-number> --repo "$ENGINE_REPO" --json title,body,files,commits
gh pr diff <pr-number> --repo "$ENGINE_REPO"
```

Scan the PR body for related PR references (`follow up of`, `based on`, `see also`, `#NNNN`). Fetch any that add important context.

Identify:
- What parameters, behaviors, or defaults were added or changed on **existing** features
- Which engine components are affected (preprocessors, matchers, methods, field types, API, email processing, etc.)

## Step 2 — Find and read the affected docs

The full `docs/` directory structure:

**SenseML reference** (`docs/Senseml reference/`):
- `preprocessors/`, `field-query-object/`, `layout-based-methods/`, `llm-based-methods/`, `computed-field-methods/`, `advanced-computed-field-methods/`, `concepts/`, `config-settings/`, `document-type-settings/`, `sections/`

**Other doc areas**:
- `docs/Email extraction/`, `docs/document extraction/`, `docs/document type classification/`, `docs/api/`, `docs/integrations/`, `docs/monitor and qa/`, `docs/welcome/`

Use Grep to search for existing mentions of the changed features/parameters across the docs tree. Read every file you'll edit before touching it.

## Step 3 — Load your guidance

Read these files before writing anything:
- `.claude/style-guide/style-guide-overview.md` — page structure, voice, formatting, cross-reference syntax
- `.claude/style-guide/sentence-word-guidance.md` — parameter descriptions, terminology, capitalization
- `.claude/preferences/editorial-preferences.md` — Frances's editorial corrections and preferences

Pay particular attention to the preferences file. It documents specific choices Frances has made that override default instincts.

## Step 4 — Plan and make the changes

<!-- rule: sensible-integrate-before-heading -->

Before you edit any file, create the branch's worktree with the first three commands in the "Branch, commit, and open a PR" step, and make every edit in that worktree. A worktree created after the edits doesn't contain them.

For each file you're editing, think through:

**Where to put new content.**
Integrate new parameters into the existing parameter table in the correct position. Integrate new behavioral notes into existing explanatory sections rather than creating new headings, unless the new content has enough substance (3+ distinct concepts, a parameter table, or a code example) to stand alone. See the preferences file's "Information architecture" section.

**Whether to update the example.**
If the PR changes behavior the existing example exercises, update the example output or config. If the PR adds a new capability the example doesn't cover, consider extending the existing example rather than adding a second one. See the preferences file's "Examples" section.

**What not to touch.**
Don't rewrite sentences that are correct and well-phrased. Don't restructure sections that aren't affected by the PR. The scope of your edits should match the scope of the PR.

## Step 5 — Branch, commit, and open a PR

Before committing, run `vale --minAlertLevel=warning <file>` and `python3 scripts/style/judge.py <file> --base origin/v0` on each page you changed. Fix Vale errors and warnings on your lines, and every judge `violation`. Read the judge's `unsure`, `review`, and `(advisory)` lines, and fix the ones you agree with. Exit code 3 means Jev was unavailable; say so in the PR body.

Branch naming: `fe_<short_description>_docs` (Frances's initials, since you're acting on her behalf).

```
git -C "$DOCS_DIR" pull
git -C "$DOCS_DIR" worktree add "$DOCS_DIR-<short-description>" -b fe_<short_description>_docs
cd "$DOCS_DIR-<short-description>"
git add <files>
git commit -m "docs: <summary>\n\nBased on sensible-hq/sensible#<pr-number>.\n\n<Co-Authored-By line from this session's attribution instructions>"
git push -u origin fe_<short_description>_docs
"$DOCS_DIR/scripts/bot/gh-bot" pr create --title "..." --body "..."
```

PR body should include:
- Bullet summary of what was added/changed
- Reference to the source PR (`sensible-hq/sensible#<pr-number>`)
- A test plan checklist for the reviewer

Return the PR URL to the user.
