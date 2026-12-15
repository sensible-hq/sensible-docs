# Handoff: pipeline for sensible#3535 (delete extractions)

Paused 2026-12-15 at Frances's request. Read this file, then `checklist.md` beside it, before doing anything.

## Where to work

| What | Worktree | Branch | PR |
| ---- | -------- | ------ | -- |
| The docs change | `/home/franc/GitHub/sensible-docs-delete-extractions` | `delete-extractions` | sensible-docs#880, open |
| Tooling fix the review needed | `/home/franc/GitHub/sensible-docs-gemini-review-spec` | `gemini-review-spec` | sensible-docs#893, open |

- Session: `delete-api`, ID `59d60daa-3a40-4c4b-8c48-6bc3edbe23d2`. A new session adds its own ID to the checklist's `Claude Code session ID:` line, comma-separated.
- Run mode: unattended, from Frances's first message ("make your own decisions, i won't be monitoring"). Unattended runs still stop for her grades and before merging.
- Engine PR sensible-hq/sensible#3535 is merged into `main`. It adds `DELETE /extractions/{id}`, turned on per account by the `extraction-deletion` feature.

## What's done

- **Docs change.** The only changed file is `reference/openapi_extraction.json`. It adds the `delete-extraction` operation and a `deleted` timestamp on the list and retrieval responses, plus shared 403, 404, and 409 responses. ReadMe's spec sync creates the reference stub page, so there's no `reference/**/*.md` edit.
- **Frances's PR review**, two comments, answered in commit `f6e74f536` with bot replies on the PR. She asked to cut the sentence added to Retrieve extraction by ID, to put the enablement sentence at the top of the description, and to cut the repeat-delete sentence, because DELETE is expected to be idempotent.
- **Blind grade, step 6.** Saved as iteration 0 on `7c636da9b96d`.
- **Gemini review, step 7.** 3 rounds ran, and round 3 failed. That's the cap, so no revision came from round 3. Feedback and responses are in this folder. Revisions: `8ce769e43` added the reason sentence (data retention policy or a customer's deletion request), and `e0ade66eb` added "You can't undo a deletion." Iterations 1 and 2 are saved on those commits.
- **Guess of Frances's grades.** Saved with iteration 2.
- **Claims.** A first pass of extract-testable-claims ran before the pipeline added the grading steps: 15 claims, in `scripts/doc-detective/testable-claims/pr-880-delete-extraction/claims/`. Nothing is approved. It has to rerun on the final draft.
- **Claims report.** A private page listing each claim, its engine evidence, and its live-test status: https://claude.ai/code/artifact/3b3d8780-d4b0-4cb5-9b0e-2a6bb6470ae0. It's an evidence list, not a doc-test report. No doc tests have run.

## Decisions made in Frances's place

- **Placement.** The operation sits under the existing "Retrieve extractions" tag rather than a new tag. The PR body flags that the tag's description doesn't fit a delete.
- **Combined spreadsheets.** The description says Sensible stops serving, but doesn't delete, a spreadsheet generated from several extractions. That's what `deleteExtractionContent` does. The PR body flags it as a publishing call.
- **No curl example.** Gemini asked for one in all 3 rounds. Each time the response disagreed: ReadMe renders a request for every operation, and sibling DELETE operations have no hand-written curl. This item is still in dispute.
- **Gemini's last round was rejected on its merits, with no revision.** It suggested a customer CLI command for turning on the feature, and none exists, because `accounts.ts` is an internal engine script. It also asked again for curl.
- **Related engine PR.** The docs PR body names sensible#3537 only as "PR 3537", so `close-docs-pr` won't relabel it. That PR has no docs label.

## Why the run is stopped

1. **The pipeline skill changed again on 2026-12-15.** It now has 13 steps. Step 8 is a new style pass, Frances grades at step 9, claims are step 10, and tests are step 11. `checklist.md` still follows the 12-step layout, where Frances grades at step 8. Migrate it to `.claude/skills/pipeline-for-pr/checklist-template.md` before running anything, the way the 9-to-12-step migration was done: keep what's filled, tick only what passed.
2. **The `v0` evidence checker fails step 7.** It counts only `docs/` commits as revisions between Gemini rounds, and both revisions changed `reference/`. sensible-docs#893 fixes this, and the review script itself, for spec-only PRs. Until #893 merges, the Stop hook keeps flagging step 7. With the checker from #893's branch, `python3 ../sensible-docs-gemini-review-spec/scripts/pipeline/step_evidence.py --checklist .claude/sessions/delete-api/checklist.md`, step 7 passes.
3. **Frances's grades are still owed.** She was asked once, before the style-pass step existed. The style pass may change the text, so ask her again after it, on the commit it grades.

## Next steps, in order

1. Migrate `checklist.md` to the 13-step template.
2. Step 8: read `.claude/skills/pipeline-for-pr/style-pass.md` in full and follow it on `reference/openapi_extraction.json`. It grades the styled draft as Claude's final iteration. The saved guess goes with iteration 2, so save a new guess after this iteration.
3. Step 9: follow `.claude/skills/grade-draft/frances.md`. Give Frances the branch link and the five questions, and stop for her grades. Show her no grade and no summary of Gemini's feedback before she saves hers. Then show her the items still in dispute from round 3, and record her decision.
4. Step 10: rerun extract-testable-claims on the final draft, replacing the claims files.
5. Step 11: blocked until Sensible engineering turns on `extraction-deletion` for the docs test account. Today a DELETE with `SENSIBLE_TEST_API_KEY` returns 403 "Feature not activated" (checked 2026-12-15). Only the 403 gate claim can be tested now.
6. Step 12: Frances reviews and merges #880 herself, then `close-docs-pr`.

## Open thread with Frances

The spec's `extra_data` description mentions Sensible's own "custom data retention policies", but no docs page explains them. If the docs ever do, the delete description could say when to delete an extraction now versus letting an account policy delete it on a schedule. Nothing is decided.
