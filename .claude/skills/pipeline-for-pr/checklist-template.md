# Checklist: pipeline for sensible#<engine-pr>

Claude Code session name: <session-name>
Claude Code session ID: <session-id>
Engine PR: sensible-hq/sensible#<engine-pr>
Docs branch: <branch, once step 4 creates it>
Docs PR: <sensible-docs#number, once step 4 opens it>
Run mode: attended
Experiment run: none
Experiment note: none
Skipped on purpose: none

Tick an item only when its skill has run and Frances has replied to the report. Steps 6 to 8 don't stop for her: tick each when its evidence block has no ❌ you can't explain. In an unattended run (`Run mode: unattended`, followed by what Frances said, quoted), tick it when its evidence block has no ❌ you can't explain, and record under the step each decision you made in her place. The checklist is an index: under each step, link the files it wrote, in backticks, rather than summarizing them, and in `Drew on:` name each input file and what the step took from it, such as the use case from the brief. A skipped step gets a `- Skipped: <reason>` line. In an experiment run, `Experiment run:` names its label, `Experiment note:` says what it tests, and `Docs PR:` names the main run's docs PR, whose records the run's are kept beside. Replace `none` after `Skipped on purpose:` with one line per step or resource the run skips as a control, `- <step N, a resource, or step N and a resource>: <reason>`, such as `- step 7: no Gemini review` or `- step 8 vale: the control`. The resources are gemini login, notion search, slack search, full style pass, vale, and jev judge. An experiment that skips the Gemini review step skips the gemini login check too. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

- [ ] **1. Research the PR** (`research-feature`, then the "Identify affected docs" step of `update-docs-from-pr`)
  - Merged into the engine's default branch, or still in an open PR:
  - Affected pages:
  - Brief: `.claude/briefs/brief-<slug>.md`
  - Existing docs PR, if any:
  - Extractor directories:
- [ ] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Sensible app URLs:
  - Settled config: `drafts/<engine-pr>/<config-name>.json`
  - Drew on:
- [ ] **3. Comment the example config** (`json5-commenter`)
  - Draft: `drafts/<engine-pr>-example.md`
  - Frances approved the comments:
  - Drew on:
- [ ] **4. Write the example page** (`create-docs-example`, content only)
  - Page:
  - Explanatory comments added to step 3's, or none:
  - Docs PR opened:
  - Drew on:
- [ ] **5. Draft the docs** (`update-docs-from-pr`, from the step after "Identify affected docs", content only)
  - Pages changed:
  - Drew on:
- [ ] **6. Claude grades the draft blind** (`grade-draft claude`, iteration 0)
  - Iteration 0 commit:
- [ ] **7. Gemini review** (`gemini-review`, then `grade-draft claude` after each revision)
  - Rounds: `.claude/sessions/<session-name>/gemini-review-round-1.md`
  - Responses:
  - Claude's iterations:
  - Gemini's investigation:
- [ ] **8. Do the style pass** (`style-pass.md`: the full style pass, Vale, and the Jev judge, then `grade-draft claude`)
  - Pages styled:
  - Vale and Jev judge results:
  - Style commit:
  - Claude's final iteration:
- [ ] **9. Frances grades the final draft** (`grade-draft frances`)
  - Claude's guess saved:
  - Frances's grades saved, and the commit she graded:
  - Frances's decision on items still in dispute:
- [ ] **10. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked:
  - Records: `scripts/doc-detective/testable-claims/pr-<docs-pr>-<feature>/`
- [ ] **11. Add tests** (`add-doc-tests`)
  - Tests added, or why not:
- [ ] **12. Hand off for merge**
  - Frances merged the docs PR:
  - `close-docs-pr` ran:
- [ ] **13. Report the effort** (`effort-report`, after post-merge edits)
  - Claim coverage:
  - Frances's check:
