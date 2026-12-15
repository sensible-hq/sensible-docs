---
name: changelog
description: Generates and publishes a monthly Sensible product changelog. Invoke whenever the user wants to write, draft, or publish a monthly changelog, or mentions writing up a release summary given a list of PRs. The user will provide PR numbers (from the frontend or backend GitHub repo, or both) and optionally a list of doc topic URLs. The skill structures the input, fetches PR context, drafts the changelog in Sensible's house style, gets user approval, then publishes as a hidden draft to readme.com.
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`, `$APP_REPO`, `$SOURCE_LABELS`. See `.claude/repos.md`.

# Sensible Changelog Skill

## Repos

- **Backend**: `$ENGINE_REPO`
- **Frontend**: `$APP_REPO`
- **Docs**: `$DOCS_REPO`

---

## Checklist and step evidence

A monthly changelog run keeps a checklist, and a script checks each of its steps from the session transcript, so a skipped step shows up in the report. Before any other step:

1. Copy `checklist-template.md` in this folder to `.claude/sessions/changelog-<month>-<year>/checklist.md` in the main checkout, with the month in lowercase, such as `changelog-december-2026`. Fill in the session name and ID; the ID is the `.jsonl` file name under `~/.claude/projects/<path-slug>/`.
2. Work through its steps in order. At the start of each step, read the file it names in full, with no offset or limit, and read it again even if you read it in an earlier step: the read opens the step's part of the transcript.
3. If you delegate drafting to subagents, still read the three style files in Steps 3–4 yourself before you assemble the entries. The checker reads only this session's transcript, and you review what the subagents wrote against those files.
4. End each step's report with its evidence block: `python3 scripts/pipeline/step_evidence.py --checklist <checklist> --step <N>`. The `Stop` hook, `.claude/hooks/pipeline_evidence_gate.py`, blocks the turn until the reply carries it. Explain any ❌ in your own words below the block, and don't edit the block.

What each step must show is in `evidence.yaml` in this folder. The design, shared with `pipeline-for-pr`, is in `design/pipeline-step-evidence/design.md`.

---

## Subskill: Fetch new release PRs

Before drafting a changelog, run the fetch subskill to pull any new release notes from Slack, annotate them, and queue them in the readme.io draft. See **`fetch-release-prs.md`** for the full flow. This is also callable on its own whenever the user wants to sync the latest PRs without drafting a changelog.

---

## Step 1: Parse input, fetch PR titles, confirm with user

The user will paste an unstructured blob. It may contain any mix of:
- PR numbers from the backend or frontend repo (possibly labeled "frontend"/"backend")
- PR numbers from the docs repo (`sensible-docs`) — labeled "docs" or inferrable from context
- Doc topic URLs (`https://docs.sensible.so/...`)
- Pasted doc content (raw markdown or prose the user has copied directly)

**1a. Parse** out each of these. For PR numbers:
- If labeled by repo, use that. If unlabeled, try fetching from all three repos in parallel and use whichever returns a valid result. If still ambiguous, ask.

For pasted doc content: treat it as the user-facing description for the associated feature — note it in the summary as "pasted content" so the user can see it was captured.

**Similarity hints**: If the user says something like "this is similar to a past change" or "find the old wording for X", note which entries need a past-changelog search and carry that forward to Step 3b.

**1b. Fetch PR titles immediately** — run in parallel so the confirmation summary is useful:
```bash
gh pr view <number> --repo <org/repo> --json number,title,mergedAt
```

**1c. Present a structured summary** for the user to review before any further work:

```
## Input summary — please confirm before I continue

**PRs:**
- [#1234](https://github.com/sensible-hq/sensible/pull/1234) — backend — "Add Remove Lines preprocessor"
- [#567](https://github.com/sensible-hq/sensible-app/pull/567) — frontend — "Batch document upload UI"
- [#89](https://github.com/sensible-hq/sensible-docs/pull/89) — docs — "Add remove-lines reference page"

**Doc topics:**
- https://docs.sensible.so/docs/remove-lines
- Pasted content: "The Remove Lines preprocessor removes matched text from all pages…"

**Skipping (no user-facing changes):**
- [#890](https://github.com/sensible-hq/sensible/pull/890) — "Refactor auth middleware" — infra only

Proceed?
```

Wait for confirmation before continuing.

---

## Step 2: Fetch full PR context

Fetch all confirmed PR bodies in parallel — this is the only batched step:
```bash
gh pr view <number> --repo <org/repo> --json title,body,mergedAt,labels
```

From each body, extract:
- What changed (the "what")
- Why it matters or how users use it (the "so what")
- Any linked doc pages or feature names

Ignore boilerplate (checklists, "how to test", internal notes). Focus on user-facing description.

**Non-user-facing PRs**: If a PR is clearly infra-only, a refactor, a test change, or has no user-visible effect, skip it. Note it under "Skipping" in the Step 1 summary.

---

## Steps 3–4: Per-entry loop (do not batch)

**Complete all sub-steps for one PR before starting the next.** Batching these steps is the most common source of skipped research and missing doc links.

Read these three files once before starting the loop — they apply to every entry:
- `$DOCS_DIR/.claude/style-guide/changelog-style-guide.md`
- `$DOCS_DIR/.claude/style-guide/writing-rules.md`
- `$DOCS_DIR/.claude/preferences/editorial-preferences.md`

---

### 3a. Source the description

Use the best available source in priority order:

1. **Pasted doc content** — if the user pasted doc text directly, use it as-is.
2. **Docs PR** — fetch body and diff:
   ```bash
   gh pr view <number> --repo "$DOCS_REPO" --json title,body,files
   gh pr diff <number> --repo "$DOCS_REPO"
   ```
   Use added lines (`+`) as the primary source.
3. **Doc URL → local file** — derive the path from the slug:
   ```
   https://docs.sensible.so/docs/remove-lines → slug = "remove-lines"
   Check: $DOCS_DIR/docs/remove-lines.md
          $DOCS_DIR/reference/remove-lines.md
   ```
4. **Code PR body** — use the user-facing description from the backend/frontend PR.
5. **MCP fallback** — `mcp__sensible-docs__search` with the feature name. Least reliable.

---

### 3b. Search past changelogs for similar entries

Do this if:
- The user flagged it as similar to a past change, **or**
- The feature is a repeat pattern (another LLM model update, another JsonLogic operator, another preprocessor parameter, another method configurability improvement)

```bash
grep -ril "<relevant terms>" \
  $DOCS_DIR/.claude/skills/changelog/references/changelogs/
```

Read the matching section. Model the new entry on the same sentence structure, level of detail, and phrasing — update only the specifics. Record the source for the review step (`https://docs.sensible.so/changelog/<slug>`).

If no past match exists, draft from scratch.

---

### 3c. Draft the entry

<!-- rule: sensible-changelog-sections --> <!-- rule: sensible-doc-links --> <!-- rule: sensible-explicit-actor --> <!-- rule: sensible-param-name-code -->

Use the **entry template** in `.claude/skills/changelog/structural-check.md`. Draft directly into the template so the doc link slot and heading format are present from the start.

Key reminders:
- Heading: `## New feature:`, `## Improvement:`, `## UX improvement:`, `## UX improvements:`, `## Deprecation:`
- Body: second person, 2–5 sentences, prose over bullets
- Doc link: `[text](doc:slug)` — every entry needs one; use `<!-- DOC LINK NEEDED -->` if no public page exists
- Parameter names: Title Case in prose — "the Ignore Form Data parameter", not `` `ignoreFormData` ``

---

### 3d. Per-entry checklist (fill out before moving to the next PR)

```
PR #NNNN — [title]
  [ ] Source: [which source was used and why]
  [ ] Past changelog: [searched / not applicable — if applicable: modeled on <month-year>]
  [ ] Entry drafted using template
  [ ] Heading type confirmed: [New feature / Improvement / UX improvement / Deprecation]
  [ ] Doc link: [slug used / DOC LINK NEEDED comment added]
```

Do not move to the next PR until all five boxes are filled.

---

### After the loop: assemble and order

Once all entries are drafted, assemble them in order: New features first, then Improvements, then UX improvements, then Deprecations. Within each group, lead with the most significant. Write the intro paragraph last (third person, no doc links).

---

## Step 5: Style check, then review with user

<!-- rule: sensible-image-syntax -->

Run Vale on the draft from the repo root: `vale --minAlertLevel=warning drafts/<month>-<year>-changelog.md`. The file name must contain `changelog`, so `.vale.ini` applies the changelog rules (JSX images, section heading types). Fix every error and warning. Glossary terms are part of Vale's `Sensible.Terminology` rule, so this replaces the separate terminology pass. Use judgment on suggestions: Google style rules often don't apply to changelogs.

Then run the **`structural-check`** subskill (`.claude/skills/changelog/structural-check.md`) to verify doc links and image format.

After fixing, print the full draft. If any entries were modeled on past changelog entries, print a reference list:

```
**Based on:**
- "Filter past extractions" (August 2023): https://docs.sensible.so/changelog/august-2023
```

Then ask:
> "Does this look right? Any edits before I publish?"

Incorporate feedback. Do not publish until the user explicitly approves.

---

## Step 6: Publish as hidden draft

Once approved, publish the draft file with `scripts/publish_changelog.py`, titled with the month and year:

```bash
python $DOCS_DIR/.claude/skills/changelog/scripts/publish_changelog.py "March 2026" < drafts/march-2026-changelog.md
```

Flags:
- (no flag) — create new draft (auto-avoids slug conflicts)
- `--update` — replace the entire body of an existing draft
- `--append` — append content to an existing draft

The script handles auth, the POST/PUT request, and prints the draft URL on success or the full error on failure.

After any update through the API, tell Frances to navigate away from the page and back before she edits it. Refreshing the ReadMe editor keeps the copy it already loaded, and saving from that copy puts the old text back over the update.

### Updating a single section without touching the rest

Use `scripts/update_section.py` when Frances has already edited the draft and you need to rewrite one section only:

```bash
cat << 'EOF' | python $DOCS_DIR/.claude/skills/changelog/scripts/update_section.py july-2026 "## Improvement: Advanced configurability"
## Improvement: Advanced configurability for the Region method

For the [Region](doc:region) method, you can now relax the criteria ...
EOF
```

The script matches the first heading that starts with the given prefix, replaces from that heading to the next `##` heading, and PUTs the full body back. All other sections are left exactly as they are.

---

## Step 7: Final steps, when Frances says she's ready

When Frances says she's ready for the final steps, follow **`final-steps.md`** in this folder: pull the live page with her edits, run Vale, check every link with `scripts/check_links.py`, proofread, and push the fixes with `scripts/push_changelog.py`, which refuses if she saved from the editor after the pull.
