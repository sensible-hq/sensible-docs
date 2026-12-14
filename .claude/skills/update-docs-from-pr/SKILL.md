---
name: update-docs-from-pr
description: 'Given a sensible-hq/sensible PR number, analyze the engine/API changes and update the sensible-docs repo accordingly, then open a PR. Handles both updating existing pages and creating new pages. Use it when the request doesn''t say whether the PR needs new pages or changes to existing ones. When it does, use create-new-doc (new pages only) or update-existing-doc (existing pages only). It updates existing OpenAPI specs for changed parameters; for new API endpoints or a new spec, use api-spec.'
argument-hint: <pr-number> [hints about affected doc areas or related PRs]
disable-model-invocation: true
allowed-tools: Bash(gh pr view:*), Bash(gh pr diff:*), Bash(gh pr create:*), Bash(gh issue list:*), Bash("$DOCS_DIR/scripts/bot/gh-bot":*), Bash(/home/franc/GitHub/sensible-docs/scripts/bot/gh-bot:*), Bash(git checkout:*), Bash(git worktree:*), Bash(git add:*), Bash(git commit:*), Bash(git push:*), Read, Glob, Grep, Edit, Write, Bash(vale:*), Bash(python3 scripts/style/judge.py:*)
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`, `$APP_REPO`, `$SOURCE_LABELS`. See `.claude/repos.md`.

You are updating the sensible-docs repo based on a pull request from the sensible-hq/sensible engine repo. This skill handles both updating existing pages and creating new pages — use it when you're not sure which is needed, or when a PR requires both.

Parse **$ARGUMENTS** as follows:
- **First token**: the PR number to analyze
- **Remaining text** (optional): free-form hints about which doc areas are likely affected, or mentions of related PRs to also read. Use these to guide your search — don't ignore them.

## Step 1 — Fetch the PR and any related PRs

Run these in parallel:
```
gh pr view <pr-number> --repo "$ENGINE_REPO" --json title,body,files,commits
gh pr diff <pr-number> --repo "$ENGINE_REPO"
```

Then scan the PR body for references to related PRs (look for phrases like "follow up of", "based on", "see also", or bare `#NNNN` links). Fetch any referenced PRs that add important context:
```
gh pr view <related-pr-number> --repo "$ENGINE_REPO" --json title,body,files
```

Read all output carefully. Identify:
- What new features, parameters, or behaviors were added or changed
- Which parts of the engine are affected (preprocessors, matchers, methods, field types, API, email processing, etc.)

## Step 2 — Identify affected docs

The full `docs/` directory structure is:

**SenseML reference** (`docs/Senseml reference/`):
- `preprocessors/` — one `.md` per preprocessor, plus `index.md`
- `field-query-object/` — `match.md`, `anchor.md`, `method.md`, `types.md`
- `layout-based-methods/` — one `.md` per method
- `llm-based-methods/`
- `computed-field-methods/`
- `advanced-computed-field-methods/`
- `concepts/` — `file-types.md`, `ocr.md`, `lines.md`, and others
- `config-settings/`
- `document-type-settings/`
- `sections/`

**Other doc areas**:
- `docs/Email extraction/` — email-specific extraction docs
- `docs/document extraction/` — general extraction guides and best practices
- `docs/document type classification/`
- `docs/api/` — API reference and tutorials
- `docs/integrations/`
- `docs/monitor and qa/`
- `docs/welcome/`

**API reference** (`reference/`):
- OpenAPI JSON spec files (glob `reference/*.json`)

If the PR touches API request/response shapes (new parameters, new fields, changed types, new endpoints), glob `reference/*.json` to find all spec files, then grep them for affected parameter or field names to determine which need updating.

Use the hints from `$ARGUMENTS` and the PR content to determine which areas are relevant. Use Grep to search for existing mentions of changed features/parameters across both `docs/` and `reference/` before deciding what to update.

Read the existing files that are relevant to the PR's changes.

## Step 3 — Read or draft the user briefs

For each page from the "Identify affected docs" step, look for its brief at `.claude/briefs/brief-<slug>.md`, where the slug is the page's file name without its extension (`brief-region.md` for `region.md`).

**If the brief exists:** read it. Let its reader profile, their questions, and its scope decide what you write and how deep you go. If this PR changes who reads the page or what they need from it, update the brief.

**If no brief exists** (most pages don't have one yet): draft one from `.claude/briefs/brief-template.md`. Pull from these sources in parallel:
- The PR body and diff, for the feature and its intended use
- Issues that mention the feature: `gh issue list --repo "$ENGINE_REPO" --search "<feature name>" --json number,title,body` and the same for `"$DOCS_REPO"`
- The existing page, if there is one: what's already there shows who it's for
- Adjacent pages in the same category: what they cover shows what this page doesn't

Save new and changed briefs in the branch's worktree in the "Create a branch and make the changes" step, so they're committed with the page edits.

When a brief shapes a content decision, say so in the PR body. For example: "Per the brief, readers arrive from the API reference and already understand document types, so I left out the intro explanation."

## Step 4 — Load guidance (required reads)

<!-- rule: sensible-full-style-pass -->

Before you write or edit any doc content, read every file in `.claude/style-guide/` and `.claude/preferences/editorial-preferences.md`. List the folder with Glob and call Read on each file it returns, rather than working from a remembered list: files get added. Don't go on to the next step until every read is done.

Inside `pipeline-for-pr`, which runs this skill for its draft, read only the template below for a new page, and leave the style guides and editorial preferences to the pipeline's style pass, which runs after its Gemini review. Run on its own, this skill reads them all here.

For a new page, the template that matches the page type is your starting structure: `reference-topic-template.md` for a SenseML reference page, `concept-topic-template.md` for a concept topic, or `integration-guide-template.md` for an integration guide. When guides conflict, follow what sibling pages do and say in the PR body which you chose.

## Step 5 — Plan the changes

For each doc change needed, determine whether to:
- **Create** a new `.md` file (for a new preprocessor, method, etc.)
- **Update** an existing file (for new parameters on an existing feature)
- **Update `index.md`** for the relevant section (whenever a new page is added)

## Step 6 — Create a branch and make the changes

Branch naming: `fe_<short_description>_docs` (Frances's initials, since you're acting on her behalf).

If a worktree for this work already exists, for example one `pipeline-for-pr` opened for the example page, work there and skip to the edits.

Otherwise, create the branch in a worktree that sits next to the main repo, not with `git checkout -b`. Run from `$DOCS_DIR`:

```
git pull
git worktree add "$DOCS_DIR-<short-description>" -b fe_<short_description>_docs
```

Then add the worktree path to `permissions.additionalDirectories` in `.claude/settings.json`, and do all remaining work in the worktree.

Make all file edits and creations. Be thorough — cover all parameters and include at least one example per new feature.

Save the briefs from the "Read or draft the user briefs" step to `.claude/briefs/` in the worktree.

## Step 7 — Style check before committing

Inside `pipeline-for-pr`, skip this step: the pipeline's style pass runs Vale, the Jev judge, and revise-doc-style on every changed page after its Gemini review. Run on its own, this skill does them here.

The Vale hook already reports on each `docs/` page as you edit it. Before committing, run Vale on every `.md` file you created or modified in `docs/`: `vale --minAlertLevel=warning <file>`.
- Fix all **errors** and **warnings** on the lines you changed before committing
- Suggestions are optional: apply them if clearly right, and skip them if they conflict with existing doc conventions

The glossary's avoid-terms are part of Vale's `Sensible.Terminology` rule. Terms that depend on context ("response", "section", "key") still need a read against `.claude/style-guide/glossary.md`.

Don't run Vale on `reference/**/*.md`: those pages are generated from the OpenAPI JSON specs. Edit the JSON instead.

Then run the Jev judge on the same files: `python3 scripts/style/judge.py <files> --base origin/v0`. It checks the judgment rules in `style-rules/judgment/` (opening sentence, explicit actor, scenario-first, and others) and needs `TYPESAFE_API_KEY`.
- Fix every `violation`. These come only from rules whose calibration earned trust.
- Read each `unsure`, `review`, and `(advisory)` line, and fix it if you agree. Leave it if you don't, and say why in the PR body.
- Exit code 3 means Jev was unavailable. Say so in the PR body; it isn't a pass.

Then apply `.claude/skills/revise-doc-style/SKILL.md` to each page you created or changed. On an existing page, apply it only to the lines this PR adds or changes; don't restyle the rest of the page. Its judge run is the one above, so don't run the judge twice.

Only proceed to the commit once all errors and warnings are resolved.

## Step 8 — Commit and open a PR

Stage only the files you changed. If the branch already has an open PR, commit and push to it, update its body, and skip `gh pr create`:
```
git add <files>
git commit -m "docs: <summary>\n\nBased on sensible-hq/sensible#<pr-number>.\n\n<Co-Authored-By line from this session's attribution instructions>"
git push -u origin <branch>
"$DOCS_DIR/scripts/bot/gh-bot" pr create --title "..." --body "..."
```

PR body should include:
- Bullet summary of what was added/changed
- Reference to the source PR (`sensible-hq/sensible#<pr-number>`), plus any related app PRs in full form (`sensible-hq/sensible-app#<pr-number>`). `close-docs-pr` finds the PRs to relabel from these references.
- A test plan checklist for the reviewer

Return the PR URL to the user.
