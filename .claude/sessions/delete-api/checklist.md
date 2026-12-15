# Checklist: pipeline for sensible#3535

Claude Code session name: delete-api
Claude Code session ID: 59d60daa-3a40-4c4b-8c48-6bc3edbe23d2
Engine PR: sensible-hq/sensible#3535
Docs branch: delete-extractions
Docs PR: sensible-docs#880
Run mode: unattended "start pipeline skill on 3535 PR, and make your own decisions, i won't be monitoring"
Experiment run: none
Experiment note: none
Skipped on purpose: none

Paused 2026-12-15. Read `handoff.md` in this folder first: the pipeline skill now has 13 steps, and this checklist still uses the 12-step layout.

Tick an item only when its skill has run and Frances has replied to the report. Steps 6 and 7 don't stop for her: tick each when its evidence block has no ❌ you can't explain. In an unattended run (`Run mode: unattended`, followed by what Frances said, quoted), tick it when its evidence block has no ❌ you can't explain, and record under the step each decision you made in her place. The checklist is an index: under each step, link the files it wrote, in backticks, rather than summarizing them, and in `Drew on:` name each input file and what the step took from it, such as the use case from the brief. A skipped step gets a `- Skipped: <reason>` line. In an experiment run, `Experiment run:` names its label, `Experiment note:` says what it tests, and `Docs PR:` names the main run's docs PR, whose records the run's are kept beside. Replace `none` after `Skipped on purpose:` with one line per step or resource the run skips as a control, `- <step N, a resource, or step N and a resource>: <reason>`, such as `- step 7: no Gemini review`. The resources are notion search, slack search, full style pass, vale, and jev judge. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

- [x] **1. Research the PR** (`research-feature`, then the "Identify affected docs" step of `update-docs-from-pr`)
  - Merged into the engine's default branch, or still in an open PR: merged into `main` 2026-11-20. Related fix sensible#3537 (sync extractions start as PROCESSING) also merged.
  - Affected pages: `reference/openapi_extraction.json` (new `DELETE /extractions/{id}` operation, new `deleted` field on the retrieval responses); new reference stub `reference/Extraction/retrieve-extractions/delete-extraction.md`. No `docs/` page mentions deleting extractions.
  - Brief: none. This step ran under the earlier pipeline, before it called `research-feature` and wrote briefs.
  - Existing docs PR, if any: none
  - Extractor directories: none. The PR adds an API endpoint, gated per account by the `extraction-deletion` feature. Both the test account and Frances's account return 403 "Feature not activated".
- [ ] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Skipped: sensible#3535 adds an API endpoint and has no extractor directory or SenseML config to upload.
  - Sensible app URLs: none
  - Settled config: none
  - Drew on: none
- [ ] **3. Comment the example config** (`json5-commenter`)
  - Skipped: no SenseML config to comment.
  - Draft: none
  - Frances approved the comments: none
  - Drew on: none
- [ ] **4. Write the example page** (`create-docs-example`)
  - Skipped: `create-docs-example` builds a section from an extractor and a golden PDF, and this PR has neither. The endpoint's example request lives in the OpenAPI spec, so step 5 creates the branch, worktree, and docs PR.
  - Page: none
  - Explanatory comments added to step 3's, or none: none
  - Full style pass: none, no page written
  - Docs PR opened: sensible-docs#880, opened in step 5
  - Drew on: none
- [x] **5. Draft the docs** (`update-docs-from-pr`, from the step after "Identify affected docs")
  - Pages changed: `reference/openapi_extraction.json`
  - Vale and Jev judge results: Vale doesn't lint JSON, so the new description prose was linted as a scratch `.md` copy: 0 errors, 0 warnings, 0 suggestions. Jev judge on the same prose: 1 candidate, ok.
  - Full style pass: read every style guide that applies to API reference prose (writing rules, glossary, overview, sentence guidance, reference template, editorial preferences, rubric, friction log) and the api-spec template; skipped the blog, changelog, concept, and integration-guide templates, which don't apply to a spec.
  - Drew on: engine PR diff (the endpoint, its status codes, what deletion keeps); `openapi_template.jsonc` (DELETE operation shape)
  - Review edits after Frances's PR comments, commit `f6e74f536`: cut the sentence added to Retrieve extraction by ID, moved the enablement sentence to the top, cut the repeat-deletion sentence.
- [x] **6. Claude grades the draft blind** (`grade-draft claude`, iteration 0)
  - Iteration 0 commit: `4487415cf9d1`
- [x] **7. Gemini review** (`gemini-review`, then `grade-draft claude` after each revision)
  - Rounds: `.claude/sessions/delete-api/gemini-review-round-1.md`, `.claude/sessions/delete-api/gemini-review-round-2.md`, `.claude/sessions/delete-api/gemini-review-round-3.md`
  - Responses: `.claude/sessions/delete-api/gemini-review-round-1-response.md`, `.claude/sessions/delete-api/gemini-review-round-2-response.md`
  - Claude's iterations: iteration 1 on `8ce769e43`, iteration 2 on `e0ade66eb`
  - Run on `review.py` from the tooling branch `gemini-review-spec` (sensible-docs#893), which adds OpenAPI specs to the reviewed draft; the version on `v0` refuses a spec-only PR.
- [ ] **8. Frances grades the final draft** (`grade-draft frances`)
  - Claude's guess saved: yes, with iteration 2 on `e0ade66eb`
  - Frances's grades saved, and the commit she graded:
  - Frances's decision on items still in dispute:
- [ ] **9. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked: none yet. A first pass ran before the pipeline added steps 6 to 8; it reruns after step 8 on the final draft.
  - Records: `scripts/doc-detective/testable-claims/pr-880-delete-extraction/claims/`
- [ ] **10. Add tests** (`add-doc-tests`)
  - Skipped: the `extraction-deletion` feature is off for the docs test account, so every deletion test would get 403. Turning it on takes `scripts/accounts.ts extraction-deletion` with `--enable` in the engine repo against production, which is Sensible engineering's call.
  - Tests added, or why not: none; see the Skipped line
- [ ] **11. Hand off for merge**
  - Frances merged the docs PR:
  - `close-docs-pr` ran:
- [ ] **12. Report the effort** (`effort-report`, after post-merge edits)
  - Claim coverage:
  - Frances's check:
