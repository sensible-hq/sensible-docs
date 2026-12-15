# Checklist: changelog <month>-<year>

Claude Code session name: <session-name>
Claude Code session ID: <session-id>

Copy this file to `.claude/sessions/changelog-<month>-<year>/checklist.md` in the main checkout before step 1, and replace `<month>-<year>` everywhere with the changelog's month in lowercase, such as `december-2026`. Tick a step only when it's done and Frances has replied to its report, or, if she said to carry on without her, when its evidence block has no ❌ you can't explain; record under the step each call you made in her place. Under each step, link the files it wrote, in backticks. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

- [ ] **1. Fetch and sort the release PRs** (`fetch-release-prs.md`)
  - Release notes covered:
  - PRs body: `drafts/prs-<month>-<year>.md`
  - PRs draft URL:
  - Cursor fetched through:
- [ ] **2. Settle the dispositions with Frances**
  - Frances's calls:
  - Entries to draft:
- [ ] **3. Draft the entries** (`SKILL.md`, Steps 1 to 4)
  - Draft: `drafts/<month>-<year>-changelog.md`
  - Past changelogs used:
  - Calls made in drafting:
- [ ] **4. Check style and structure** (`SKILL.md` Step 5, then `structural-check.md`)
  - Vale result:
  - Doc links checked:
- [ ] **5. Publish the hidden draft** (`SKILL.md` Step 6)
  - Hidden draft URL:
  - Frances approved:
- [ ] **6. Proofread and check links, when Frances says she's ready** (`final-steps.md`)
  - Pulled at:
  - Fixes pushed:
  - Left as is, with why:
- [ ] **7. Update the cursor after Frances publishes** (`checklist.md`, "Publishing flow")
  - Published URL:
