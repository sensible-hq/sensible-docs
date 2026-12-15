# pipeline-for-pr: the style pass

<!-- rule: sensible-full-style-pass -->

Step 8 of `pipeline-for-pr`. Steps 4 and 5 wrote the draft's content, and the Gemini review revised it. This step brings every changed docs page to house style once, after the last content change, then grades the result, so your last grade and Frances's judge the same commit. It doesn't stop for Frances. Read this file when the step starts, not before, because the evidence check opens the step's window at this read.

Change how the pages say things, not what they say. If a style rule would change a claim, a default, or what the example shows, leave the line as it is and say so in the report, because the review checked that content.

## 1. Find the pages

The pages are every file under `docs/` that the docs PR changes: `git -C <worktree> diff --name-only origin/v0...HEAD -- docs/`. That's the example page from step 4, step 5's pages, and any page a revision added. List each in backticks in the checklist's `Pages styled:` field.

## 2. Do the full style pass

<!-- rule: sensible-full-style-pass -->

Do the full style pass `CLAUDE.md` requires for a docs change, reading each file in full in this step, even if you read it earlier in the run, because the evidence check counts only this step's reads:
- Every file in `.claude/style-guide/`. List the folder and read each file it returns, rather than working from a remembered list: files get added.
- `.claude/preferences/editorial-preferences.md`.
- `.claude/skills/revise-doc-style/SKILL.md`. Apply it to each page. On an existing page, apply it only to the lines the PR adds or changes; don't restyle the rest of the page.

When guides conflict, follow what sibling pages do, and say in the PR body which you chose.

## 3. Run Vale and the Jev judge

Run Vale on each page, `vale --minAlertLevel=warning <page>`, and fix every error and warning on the lines the PR changes. Suggestions are optional.

Then run the Jev judge on the same pages, `python3 scripts/style/judge.py <pages> --base origin/v0`, once, after your last edit; revise-doc-style's own judge run is this one. Fix every `violation`. Read each `unsure`, `review`, and `(advisory)` line, fix it if you agree, and say in the PR body why you left any. Exit code 3 means Jev was unavailable: say so, because it isn't a pass.

Put each page's Vale and Jev results, and anything you left and why, in the checklist's `Vale and Jev judge results:` field.

## 4. Commit and push

Commit the styled pages, push to the docs PR, and update its body with the style choices from steps 2 and 3. Name the commit in `Style commit:`.

## 5. Grade the styled draft

Read `.claude/skills/grade-draft/SKILL.md` in full, and follow its `claude` invocation on the style commit with `--iteration <k>`, where `k` is one more than your last iteration in step 6 or 7. Grade it fresh, as that skill says. Name the iteration and its commit in `Claude's final iteration:`, and keep the grade out of every reply.

Then go on to step 9, Frances's grade of this commit, without stopping.
