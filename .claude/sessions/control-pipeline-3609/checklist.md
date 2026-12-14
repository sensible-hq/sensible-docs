# Checklist: pipeline for sensible#3609

Claude Code session name: experiment-type-def (renamed from control-pipeline-3609; the folder keeps the old name)
Claude Code session ID: 67f86238-ff3b-4d25-b5ed-839144f26250
Engine PR: sensible-hq/sensible#3609
Docs branch: variables-claims
Docs PR: sensible-docs#885
Run mode: unattended "make your own decisions i won't monitor"
Split: sensible-docs#885 (branch named-types-control-3609) holds docs only; sensible-docs#891 (branch named-types-control-3609-pipeline, stacked on it) holds everything else. The Docs branch line names the pipeline branch because its worktree holds every file the evidence check reads.
Record store: grades, Gemini rounds, and effort records go to `/home/franc/experiment-records/control-pipeline-3609/`, not the private repo, because Frances asked this experiment not to touch sensible-docs-private. Every draft_grade.py, review.py, and effort.py command runs with `DOCS_EFFORT_DIR=/home/franc/experiment-records/control-pipeline-3609/docs-effort GEMINI_REVIEW_STORE=/home/franc/experiment-records/control-pipeline-3609/draft-grades`. The folder isn't a git clone, so nothing is pushed.

Tick an item only when its skill has run and Frances has replied to the report. Steps 6 and 7 don't stop for her: tick each when its evidence block has no ❌ you can't explain. In an unattended run (`Run mode: unattended`, followed by what Frances said, quoted), tick it when its evidence block has no ❌ you can't explain, and record under the step each decision you made in her place. The checklist is an index: under each step, link the files it wrote, in backticks, rather than summarizing them, and in `Drew on:` name each input file and what the step took from it, such as the use case from the brief. A skipped step gets a `- Skipped: <reason>` line. `scripts/pipeline/step_evidence.py` reads this file, so keep each field's name and colon, and list every session's ID on the session ID line, separated by commas.

- [x] **1. Research the PR** (`research-feature`, then the "Identify affected docs" step of `update-docs-from-pr`)
  - Merged into the engine's default branch, or still in an open PR: merged into `main` on 2026-12-04
  - Affected pages: new concept page `docs/Senseml reference/concepts/variables.md`; pointers from `docs/Senseml reference/field-query-object/types.md` and `docs/Senseml reference/field-query-object/anchor.md`
  - Brief: `.claude/briefs/brief-variables.md`
  - Existing docs PR, if any: not searched. Frances set this as a control run that must know nothing about other docs PRs, worktrees, or sessions, so I skipped the `gh pr list` search for an existing docs PR.
  - Extractor directories: `extractors/sensible/named_types`, `extractors/sensible/named_types_scope`
  - Decisions made in Frances's place: a new concept page "Type variables", a sibling of "Anchor variables", because the feature copies anchor variables' syntax and scoping and the Notion request is titled "Type Variables". The main page gets the brief; types.md and anchor-nuances.md get only cross-links.
- [x] **2. Upload the extractor** (`upload-pr-extractor`, or adapted)
  - Sensible app URLs: https://app.sensible.so/editor/?d=named_types_control&c=all&g=number_separators, https://app.sensible.so/editor/?d=named_types_scope_control&c=all&g=number_separators, https://app.sensible.so/editor/?d=named_types_control&c=european_amounts&g=number_separators
  - Settled config: `drafts/3609/european_amounts.json`
  - Drew on: `.claude/briefs/brief-variables.md`, for the use case: European-format amounts, with one compose type reused across many fields and table columns.
  - Decisions made in Frances's place: uploaded to new doc types with a `_control` suffix so this control run doesn't overwrite another run's configs in the account. Settled on a new config rather than the PR's test config, which suppresses raw tables and mixes inline types on purpose to test parity. The settled config builds `euAmount` from 2 smaller named types and uses it on 2 table columns and 2 fields; an API extraction returned 300000, 275123, and 24000.5 as expected, with no errors.
- [x] **3. Comment the example config** (`json5-commenter`)
  - Draft: `drafts/3609-example.md`
  - Frances approved the comments: unattended run; I settled them. Canonical comments added for the JSON5 header, `id`, `anchor`, `type` on the first table field, and the `row` method.
  - Drew on: `drafts/3609/european_amounts.json`, the settled config, copied unchanged into the draft's JSON block.
  - Decisions made in Frances's place: no canonical comment on `"type": "typeDefinition"`, the first `type` key, because the reference's `type` comment describes a data type and would be wrong there; it went on the first data-type field instead. No `pattern` comment, because the reference's says capturing groups aren't supported, which is wrong for `replace`, where `commaDecimal` uses `$1`. One-line objects (`start`/`match`, `stop`) left uncommented. `typeDefinition`, `name`, `definition`, `ref`, `replace`, `replaceWith`, `compose`, `types`, `textTable`, `columns`, `minX`, `maxX` have no reference entry; step 4 explains them.
  - A `drafts/3609-example.md` from outside this run already existed. I copied it unread to `drafts/3609-example.md.bak-before-control-run` before overwriting it.
- [x] **4. Write the example page** (`create-docs-example`)
  - Page: `docs/Senseml reference/concepts/variables.md`
  - Explanatory comments added to step 3's, or none: 6, on `typeDefinition`, both `pattern` keys, the first `ref` inside `compose`, the first table-column `ref`, and the first field `ref`. Step 3's comments are unchanged.
  - Full style pass: read every file in `.claude/style-guide/`, `.claude/preferences/editorial-preferences.md`, and `.claude/skills/revise-doc-style/SKILL.md`; Vale shows 0 errors and 0 warnings; the Jev judge made 0 calls on this concept page and skipped only `sensible-copy-sibling-wording`, which is manual.
  - Docs PR opened: https://github.com/sensible-hq/sensible-docs/pull/885
  - Evidence note: the first check flagged the brief and the comment reference as read only in earlier steps; I re-read both in this step, and neither changed the page.
  - Drew on: `.claude/briefs/brief-variables.md` for the 19-field use case in the opening and the example's framing; `drafts/3609-example.md` for the commented config, used unchanged plus explanatory comments.
  - Decisions made in Frances's place: a new concept page beside Anchor variables rather than a section on Types, because the feature's syntax and scoping copy anchor variables. Example document: the engine PR's golden, which has no PII. Ran the example with `SENSIBLE_API_KEY` as the pipeline says. Heading "Extract amounts with decimal commas" rather than "Parse European-format amounts", which Vale flagged twice.
- [x] **5. Draft the docs** (`update-docs-from-pr`, from the step after "Identify affected docs")
  - Pages changed: `docs/Senseml reference/concepts/variables.md`, `docs/Senseml reference/field-query-object/types.md`, `docs/Senseml reference/field-query-object/anchor.md`
  - Vale and Jev judge results: Vale shows 0 errors and 0 warnings on the new page and on the changed lines of the other 2 pages. Jev: 1 advisory `unsure` on the new page's Errors heading (sensible-integrate-before-heading, p 0.32), kept because errors are a distinct topic with 2 paragraphs; 3 violations on types.md, all on existing lines 171, 278, and 512 that this PR doesn't touch, left alone.
  - Full style pass: re-read every file in `.claude/style-guide/`, `.claude/preferences/editorial-preferences.md`, and `.claude/skills/revise-doc-style/SKILL.md` in this step; revise-doc-style cut the example intro to one sentence.
  - Drew on: `.claude/briefs/brief-variables.md` for the reader's questions, which set the sections: syntax, where a ref can go, the no-extra-keys rule, scope, and errors; and for its exclusions: no per-method error table and no lookup limit.
  - Decisions made in Frances's place: concept-template opening ("Define a type once…"), as concept pages allow, rather than the reference-page third-person fragment. types.md and anchor-nuances.md get one-sentence pointers only.
- [x] **6. Claude grades the draft blind** (`grade-draft claude`, iteration 0)
  - Iteration 0 commit: `385256ae3077`, saved to the temp store
  - Evidence note: types.md shows ❌ for a full read. This PR adds 1 line to that 1,179-line page; I graded from lines 1-60, which hold the change, and the diff. Reading the rest wouldn't change the grade of this draft.
- [x] **7. Gemini review** (`gemini-review`, then `grade-draft claude` after each revision)
  - Rounds: `.claude/sessions/control-pipeline-3609/gemini-review-round-1.md`, `.claude/sessions/control-pipeline-3609/gemini-review-round-2.md`, `.claude/sessions/control-pipeline-3609/gemini-review-round-3.md`
  - Responses: `.claude/sessions/control-pipeline-3609/gemini-review-round-1-response.md`, `.claude/sessions/control-pipeline-3609/gemini-review-round-2-response.md`
  - Claude's iterations: iteration 1 on `fc64a8f6d`, iteration 2 on `0bc28609f`, both in the temp store
  - Round 1 first exited 3 on an expired gcloud login; Frances logged in and it reran. 3 rounds ran; round 3 failed, so its items wait for Frances after she grades. Timing: 37s in review.py across 3 rounds, 1m33s between rounds.
- [x] **8. Frances grades the final draft** (`grade-draft frances`)
  - Claude's guess saved: yes, in the temp store, with iteration 2
  - Frances's grades saved, and the commit she graded: yes, `7911c80b57d2`, in the temp store
  - Frances's decision on items still in dispute: accept the draft as graded (Q1 a), then edit it after grading, starting with a style pass, Vale, and claims extraction.
- [x] **9. Extract testable claims** (`extract-testable-claims`)
  - Claims Frances picked: regenerated after post-grade edits, 15 claims in `.claude/sessions/control-pipeline-3609/claims-v2/`; she picked rows b–h (Q5 b) and approved the proposed table (Q6 a). After her post-merge edit cut the visibility list, 5 record-only claims remain on the page and are recorded; the rounding example (priority 2) was for step 10.
  - Records: `scripts/doc-detective/testable-claims/pr-885-variables/`
- [ ] **10. Add tests** (`add-doc-tests`)
  - Skipped: Frances closed out the run ("we can just close out") before the rounding example's runnable markup was added.
  - Tests added, or why not:
- [x] **11. Hand off for merge**
  - Frances merged the docs PR: yes, #885 as 6aae281ac and #891 as dd1d40f22
  - `close-docs-pr` ran: yes, early (before steps 9 and 10 finished); issue #894 created and closed, no label change because sensible-hq/sensible#3609 has no labels, worktrees removed
- [x] **12. Report the effort** (`effort-report`, after post-merge edits)
  - Claim coverage: unknown in the report, which ran before the claim records merged (sensible-docs#895); 5 of the 15 extracted claims are recorded. Frances said not to rerun the report.
  - Frances's check: M, against Claude's guess of XL; no reason given. Saved in the temp store.

## Post-grade edits

- Restructure (Frances, 2026-12-14): merged Anchor variables (`anchor-nuances.md`, moved with history) and the new Type variables page into one Variables concept page, `docs/Senseml reference/concepts/variables.md`, with an Anchor variables section and a Type variables section. Types gets a Notes section that points to it, as Anchor's Notes does. Claims tested in step 9 are saved in `.claude/sessions/control-pipeline-3609/claims-pending/` until Frances approves priorities.
