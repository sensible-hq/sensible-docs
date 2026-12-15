# Subskill: Fetch Release PRs

Maintains a cursor, fetches new release notes from #engineering, annotates each PR with a disposition, and pushes the result to a hidden `prs-<month>-<year>` draft on readme.io.

**Cursor file:** `.claude/skills/changelog/release-notes-cursor.yaml` (in sensible-docs repo)
**Publish script:** `.claude/skills/changelog/scripts/publish_changelog.py`

---

## Step 0 — Check for published changelogs not in the cursor

Before showing the cursor, reconcile the cursor's `changelog_history` against what's actually published on readme.io. This catches the common case where a changelog was published but the cursor wasn't updated.

1. Read the cursor. Note the most recent entry in `changelog_history` and its `release_notes_through` date.
2. Run:
   ```bash
   python $DOCS_DIR/.claude/skills/changelog/scripts/publish_changelog.py --list
   ```
   This returns all existing changelog slugs from readme.io, one per line.
3. Filter for slugs matching `<month>-<year>` that fall **after** the most recent `changelog_history` entry. Ignore `prs-*` slugs, scratchpad slugs, and any with a `-2`/`-3` suffix.
4. For any such slug that is **not** in `changelog_history`, flag it before printing the cursor:
   ```
   ⚠ Found published changelog not recorded in cursor: august-2026
     https://docs.sensible.so/changelog/august-2026
   ```
   Ask: "Do you want me to add this to the cursor history before continuing? I'll need the release note date range it covered."
5. If the user confirms and provides the range, update `changelog_history` and `last_changelog_through` before proceeding to Step 1.
6. If all `<month>-<year>` slugs are already in `changelog_history`, continue to Step 1 without comment.

---

## Step 1 — Read and show the cursor

Read `release-notes-cursor.yaml`. If the file is missing, stop and tell the user.

Print:
```
Cursor state:
  Last fetch:              <last_fetched>
  Last message:            <latest_message_date_cursor> (ts: <last_message_ts>)
  Last changelog through:  <last_changelog_through>
  History:                 <N> changelogs tracked (most recent: <last changelog slug>)
```

Ask: "Does this look right, or do you want to adjust the start point before I fetch?"

---

## Step 2 — Fetch new release notes from #engineering

Call `mcp__claude_ai_Slack__slack_search_public_and_private` with:
- `query`: `release notes in:engineering after:<latest_message_date_cursor>`
- `sort`: `timestamp`
- `sort_dir`: `asc`
- `include_bots`: `true`
- `limit`: 20

If 0 results: tell the user nothing is new since `<latest_message_date_cursor>` and stop.

Print each result with its date and bullet items so the user can see what came in before annotating.

---

## Step 3 — Annotate each PR with a disposition

The categorization rules live in `references/categorization-rules.md`. Read that file before annotating. Then for each bullet item, add an inline disposition as a comment-style code span, so it reads as a comment but still renders:

```
- <item text> (#NNNN) `/* document / investigate / skip: <brief reason> */`
```

Don't use a real HTML or MDX comment (`<!-- -->`, `{/* */}`): ReadMe hides comments on the rendered page, so Frances can't see the dispositions. If the reason contains a backtick, wrap the span in double backticks.

Do not reorder items or change any other formatting.

---

## Step 4 — Push to readme.io

Determine the title from the current month: `prs-<month>-<year>` (for example, `prs-july-2026`).

Format the body with a dispositions summary at the top, followed by the annotated release notes:

```
## Disposition summary (fetched <YYYY-MM-DD>)

**document** (N):
- #XXXX (brief label)
- #XXXX (brief label)

**investigate** (N):
- #XXXX (brief label)
- #XXXX (brief label)

**skip** (N):
- #XXXX, #XXXX, ... (brief summary of categories)

---

## Release notes fetched <YYYY-MM-DD> (cursor was <latest_message_date_cursor>)

### <date>
- item <!-- comment -->
...
```

Save the body to `drafts/prs-<month>-<year>.md` in the main checkout, such as `drafts/prs-december-2026.md`. The changelog checklist's evidence checks read that file for a disposition on every PR, so don't write it only to a temp file. If you change the body later, such as for Frances's calls, edit this file and push it again with `--update`.

Check whether the slug already exists by attempting to fetch it. If it exists, append (`--append`). If not, create it (no flag).

```bash
python $DOCS_DIR/.claude/skills/changelog/scripts/publish_changelog.py "prs-<month>-<year>" [--append] < drafts/prs-<month>-<year>.md
```

Print the hidden draft URL on success.

---

## Step 5 — Update the cursor

Update `release-notes-cursor.yaml`:
- `last_fetched`: today's date
- `last_message_ts`: `message_ts` of the most recent message fetched
- `latest_message_date_cursor`: human-readable date of that message

Do NOT touch `last_changelog_through` or `saved_for_later` — those are only updated during publishing (see `checklist.md`).

---

## Step 6 — Confirm

Print:
```
✓ Fetched <N> release note batch(es) (<date range>)
✓ Draft: https://docs.sensible.so/update/changelog/prs-<month>-<year>
✓ Cursor updated to <latest_message_date_cursor> (ts: <last_message_ts>)

Next fetch will start after: <latest_message_date_cursor>
```
