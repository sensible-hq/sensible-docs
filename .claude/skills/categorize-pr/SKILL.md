---
name: categorize-pr
description: 'Given one engine PR (sensible-hq/sensible) or app PR (sensible-hq/sensible-app), decide whether it needs documentation work: returns a disposition of document, investigate, or skip with a one-sentence reason, using the changelog''s categorization rules. Invoke when the request asks whether a specific PR needs docs, or asks to triage or categorize a PR. It doesn''t write docs: to write them, use update-docs-from-pr; to find out why a feature exists, use research-feature; to annotate a whole month of release notes, use changelog.'
argument-hint: <pr-number> [sensible|sensible-app] (repo defaults to sensible)
disable-model-invocation: true
allowed-tools: Bash(gh pr view:*), Bash(gh pr diff:*), Read
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`, `$APP_REPO`, `$SOURCE_LABELS`. See `.claude/repos.md`.

Given a PR, decide whether it needs documentation work.

Parse **$ARGUMENTS**:
- **First token**: the PR number
- **Second token** (optional): `sensible` for `"$ENGINE_REPO"` (the default) or `sensible-app` for `"$APP_REPO"`

## Step 1 — Fetch the PR

```bash
gh pr view <pr-number> --repo <repo> --json number,title,body,labels,mergedAt,files
```

Read the title, body, labels, and changed files. Labels are direct signals:
- `doc_changes_needed`: return `document`.
- `docs_dont_publicly_doc`: return `skip`.
- `docs_done`: the docs already shipped. Say so in the reason.

If the title and body don't show what changed, read the diff with `gh pr diff <pr-number> --repo <repo>`.

## Step 2 — Read the categorization rules

Read `.claude/skills/changelog/references/categorization-rules.md` before making any call, and apply the rules as written. The `changelog` skill's `fetch-release-prs.md` annotates release notes from the same file.

## Step 3 — Return the disposition

Output exactly this format:

```
PR #NNNN — <title>

Disposition: document | investigate | skip
Reason: <one sentence>
```

If the disposition is `document`, also add:
```
Docs action: update existing page | create new page | both
Likely affected area: <for example, "layout-based-methods/region.md", "preprocessors/", "api/">
```

Add no other commentary. The caller uses this output to decide what to do next: for `document`, that's usually `update-docs-from-pr` or `pipeline-for-pr`.
