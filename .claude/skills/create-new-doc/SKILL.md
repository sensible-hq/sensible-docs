---
name: create-new-doc
description: 'Given a sensible-hq/sensible PR number, create new sensible-docs reference pages for new methods, preprocessors, or other features introduced by the PR — then open a PR. Use this skill when you already know the PR adds something new that needs a new doc page. If the request doesn''t say the PR adds something new, use update-docs-from-pr. For new API endpoints, use api-spec.'
argument-hint: <pr-number> [hints about what's being added or related PRs]
disable-model-invocation: true
allowed-tools: Bash(gh pr view:*), Bash(gh pr diff:*), Bash(gh pr create:*), Bash(gh issue list:*), Bash("$DOCS_DIR/scripts/bot/gh-bot":*), Bash(/home/franc/GitHub/sensible-docs/scripts/bot/gh-bot:*), Bash(git checkout:*), Bash(git worktree:*), Bash(git -C:*), Bash(git add:*), Bash(git commit:*), Bash(git push:*), Bash(vale:*), Bash(python3 scripts/style/judge.py:*), Read, Glob, Grep, Edit, Write
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`, `$APP_REPO`, `$SOURCE_LABELS`. See `.claude/repos.md`.

You are creating new sensible-docs reference pages based on a pull request from the sensible-hq/sensible engine repo.

Parse **$ARGUMENTS** as follows:
- **First token**: the PR number to analyze
- **Remaining text** (optional): hints about what's being added, related PRs, or which doc category it belongs to

## Step 1 — Fetch the PR and any related PRs

Run in parallel:
```
gh pr view <pr-number> --repo "$ENGINE_REPO" --json title,body,files,commits
gh pr diff <pr-number> --repo "$ENGINE_REPO"
```

Fetch any related PRs referenced in the body. Identify:
- What new feature is being introduced (method, preprocessor, field type, config option, etc.)
- All its parameters, defaults, and behaviors
- Which doc category it belongs to (layout-based methods, LLM methods, preprocessors, computed field methods, etc.)

## Step 2 — Orient yourself in the docs tree

Locate the right subdirectory under `docs/Senseml reference/<category>/`. Check what's already there. Read `index.md` for that category — you'll add a link to it. Read 1–2 nearby pages in the same category so your new page matches their conventions.

The full `docs/` structure:

**SenseML reference** (`docs/Senseml reference/`):
- `preprocessors/`, `field-query-object/`, `layout-based-methods/`, `llm-based-methods/`, `computed-field-methods/`, `advanced-computed-field-methods/`, `concepts/`, `config-settings/`, `document-type-settings/`, `sections/`

**Other doc areas**:
- `docs/Email extraction/`, `docs/document extraction/`, `docs/document type classification/`, `docs/api/`, `docs/integrations/`, `docs/monitor and qa/`, `docs/welcome/`

## Step 3 — Draft the user brief

Before you write the page, draft its brief from `.claude/briefs/brief-template.md`. Name it `.claude/briefs/brief-<slug>.md`, where the slug is the new page's file name without its extension (`brief-region.md` for `region.md`). If a brief by that name already exists, read it and update it instead.

Pull from these sources in parallel:
- The PR body and diff, for the feature and its intended use
- Issues that mention the feature: `gh issue list --repo "$ENGINE_REPO" --search "<feature name>" --json number,title,body` and the same for `"$DOCS_REPO"`
- The adjacent pages you read in the "Orient yourself in the docs tree" step: who reads those pages shows who reads this one

The brief says who you're writing for before you write a word. The page's depth, vocabulary, and what it includes or leaves out all follow from it.

Write the brief in the branch's worktree, so it's committed with the page. If the worktree doesn't exist yet, create it first with the first three commands in the "Branch, commit, and open a PR" step.

When the brief shapes a content decision, say so in the PR body. For example: "The brief notes readers arrive from search and may not have a config set up yet, so the example starts from a minimal config."

## Step 4 — Load guidance (required reads)

<!-- rule: sensible-full-style-pass -->

Before you write any doc content, read every file in `.claude/style-guide/` and `.claude/preferences/editorial-preferences.md`. List the folder with Glob and call Read on each file it returns, rather than working from a remembered list: files get added. Don't go on to the next step until every read is done.

The template that matches the page type is your scaffold: `reference-topic-template.md` for a SenseML reference page (new method, preprocessor, field type, and so on; it includes category-specific variants for layout-based, LLM-based, computed field, preprocessor, and object pages), or `integration-guide-template.md` for an integration guide (new Zapier, SDK, or API tutorial). When guides conflict, follow what sibling pages do and say in the PR body which you chose.

## Step 5 — Write the new page

<!-- rule: sensible-realistic-example-data --> <!-- rule: sensible-value-column-format -->

Before you edit any file, create the branch's worktree if the brief step hasn't already, with the first three commands in the "Branch, commit, and open a PR" step, and make every edit in that worktree. A worktree created after the edits doesn't contain them.

Use the template as your scaffold. Cover:
- All parameters: required/optional/deprecated status, types, defaults
- At least one complete example with config + output (+ example document image if it's a visual/layout method)
- A Notes section if there are edge cases, performance characteristics, or related-method guidance that doesn't fit cleanly in parameter descriptions

For the example:
- Choose data that illustrates *why* the feature is useful, not just that it runs
- Truncate output to 2–3 representative rows + `"..."` if the result is a list or array
- One well-chosen example is better than a "basic" + "advanced" pair. Give separate examples only to separate scenarios. <!-- rule: sensible-example-per-scenario -->

After writing the page, update `index.md` for the category to include a link to the new page.

## Step 6 — Branch, commit, and open a PR

Before committing, run `vale --minAlertLevel=warning <file>` and `python3 scripts/style/judge.py <file> --base origin/v0` on each page you changed. Fix Vale errors and warnings on your lines, and every judge `violation`. Read the judge's `unsure`, `review`, and `(advisory)` lines, and fix the ones you agree with. Exit code 3 means Jev was unavailable; say so in the PR body. Then apply `.claude/skills/revise-doc-style/SKILL.md` to each new page; its judge run is the one above, so don't run the judge twice.

Branch naming: `fe_<short_description>_docs` (Frances's initials, since you're acting on her behalf).

```
git -C "$DOCS_DIR" pull
git -C "$DOCS_DIR" worktree add "$DOCS_DIR-<short-description>" -b fe_<short_description>_docs
cd "$DOCS_DIR-<short-description>"
git add <files>
git commit -m "docs: add <feature> reference page\n\nBased on sensible-hq/sensible#<pr-number>.\n\n<Co-Authored-By line from this session's attribution instructions>"
git push -u origin fe_<short_description>_docs
"$DOCS_DIR/scripts/bot/gh-bot" pr create --title "..." --body "..."
```

PR body should include:
- What page was created and what feature it documents
- Reference to the source PR (`sensible-hq/sensible#<pr-number>`)
- A test plan checklist for the reviewer

Return the PR URL to the user.
