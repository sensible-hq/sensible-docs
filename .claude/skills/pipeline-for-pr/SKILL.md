---
name: pipeline-for-pr
description: Take one sensible-hq/sensible engine PR from research to a tested docs PR by running the docs skills in order, stopping for Frances's review after each step. Research the PR, upload its extractor, comment the example config, write the example page and draft the docs as content only, grade the draft blind, revise it through Gemini's review, which runs on its own, do the full style pass on the reviewed draft and grade it again, have Frances grade that final draft, extract testable claims, add tests, then, after the merge and her post-merge edits, report the effort the PR took. Invoke when Frances asks to run the pipeline, or to take an engine PR "all the way" or "end to end".
argument-hint: <engine-pr-number> [hints about affected doc areas or related PRs]
disable-model-invocation: true
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`, `$APP_REPO`, `$SOURCE_LABELS`. See `.claude/repos.md`.

This skill runs other skills in order. It adds no writing rules of its own: each step follows the named skill's `SKILL.md` and its rules. Run a step by reading that file in full and following it, because most of these skills can't be invoked from another skill. Read a step's skill files when the step starts, not ahead of it, because the evidence check opens a step's window at that read and closes the previous step's window there. When this skill names a step of another skill, it names the step by its heading, because step numbers change.

Parse **$ARGUMENTS** as follows:
- **First token**: the engine PR number.
- **Remaining text** (optional): hints about the affected doc areas or related PRs. Pass them on to every step that takes hints.

## How the steps hand off

Stop after every step except steps 6, 7, and 8. Report what the step produced and what Frances should check, then wait for her to reply. Steps 6 to 8, your blind grade, Gemini's review, and the style pass, run on into step 9 without stopping, because Frances asked for the review to run on its own; step 9 stops for her to grade the final draft. Her reply is input to the next step: carry her corrections forward, and don't start the next step until she says to. She can skip a step or jump to one by name. An unattended run, described below, doesn't stop.

End every step's report with its evidence block, which a script writes rather than you:

```
python3 scripts/pipeline/step_evidence.py --checklist <checklist>
```

It checks the current step, the first one neither ticked nor skipped, against `evidence.yaml` in this skill's folder: that you read the step's skill files in full, ran its commands and searches, produced its files and commits, and filled its checklist fields. Only what happened between the step's start and the next step's start counts. Each line links to the transcript line, file line, or commit that proves it. Paste the block verbatim. If a line is ❌ or ⚠️, explain it after the block, and don't edit the block. Add `--step N` to check another step. A step that hasn't started gets a one-line status instead of a block.

The `Stop` hook `.claude/hooks/pipeline_evidence_gate.py` runs the same check and won't let a turn end until the reply has carried the block of the current step, once it has started, and of every step ticked since the last block shown. So a step can't be reported without its evidence.

## Content first, style after the review

<!-- rule: sensible-full-style-pass -->

Steps 4 and 5 write content only, and step 8 does the style work once, on the draft the Gemini review left. Gemini's revisions change the text, so a style pass before the review would have to run again after it. Inside this pipeline:
- Steps 4 and 5 don't do the full style pass, run Vale on the pages, or run the Jev judge, even where the skill they follow says to. Step 7 doesn't either. The write-time Vale hook still reports on each edit; fix what it blocks, and leave the rest for step 8.
- Step 8 does the full style pass `CLAUDE.md` requires, Vale, and the Jev judge on every changed docs page, then you grade the styled draft, so your last grade and Frances's judge the same commit.
- Steps 10 and 11 work from that styled commit.

## Unattended runs

Frances may start a run, or switch one, to unattended, for example by saying she won't be monitoring and you should make your own decisions. Set the checklist's `Run mode:` line to `unattended`, followed by what she said, quoted. Set it back to `attended` when she says she's back. In an unattended run:
- Tick a step when its evidence block shows no ❌ that you can't explain, rather than after her reply.
- Under the step, where her reply would go, record each decision you made in her place and why, such as the config you settled on or the comments you kept.
- Go on to the next step without stopping. Every step's report and evidence block still goes in the reply, so a turn that finishes several steps ends with each of their blocks.
- Still stop for step 9's grades, which only she can give, and before step 12's merge, which she does herself. Also stop before anything the repo's rules say needs her word, such as a missing test key or a rule pair to settle.
- Don't skip steps 7, 8, or 9 on your own. Later steps' evidence is gated on them, and only Frances can skip them.

Everything else stays the same: each step follows its skill in full, the evidence check and the `Stop` hook work as in an attended run, and a skipped step still gets its `Skipped:` line.

## Experiment runs

An experiment run re-runs the pipeline on a PR that already has a main run, to test what a change does to the result, such as drafting without the full style pass. Frances starts one by saying she's running an experiment; set it up with `.claude/skills/experiment-run/SKILL.md`, then run the steps here. Its checklist's `Experiment run:` line names its label, and `Skipped on purpose:` lists each step or resource it skips as a control, with the reason, before step 1 starts. A controlled skip is part of the experiment, not a failure. Only Frances chooses what an experiment skips.

In an experiment run:
- Don't run a step skipped on purpose. It needs no evidence block, the evidence check shows it as ⏭️ with the reason, and a later step's gate on it passes. If a later step reads its files, fill the skipped step's fields with the main run's files, such as the settled config, and copy them into the run's worktree; otherwise the later step's read and `Drew on:` checks fail, and say after its block that they fail because of the skip.
- Run a step that uses a resource skipped on purpose, such as Vale in step 8, without that resource. Its check shows ⏭️ with the reason, and the step's report says what was left out.
- Pass `--run <label>` to every `draft_grade.py`, `review.py`, and `effort.py` command, after the subcommand and PR number, or put `DOCS_EVAL_RUN=<label>` in the same command. The evidence check fails a command that saved to another run's record. Without the label, a save goes to the main run's record, where the main run's refusals block it.
- Steps 6 and 9, the grades, are the measurement, so an experiment doesn't skip them. To test the run without the style pass, skip its resources in step 8, such as `step 8 full style pass`, rather than step 8, so your final grade still runs.
- Step 4 pushes the branch and opens no PR. Steps 12 and 13 are skipped on purpose in every experiment: an experiment branch is never merged, and `effort.py` measures a merged PR. The comparison is in the records, not in a review.

## Handoffs

Steps hand off through files, not through chat. Each step below has a **Reads:** line, the files it must read before it starts its work, and a **Writes:** line, the files it leaves for later steps. List each written file in backticks in the step's checklist field, so the checklist is an index of the run's files rather than a summary of them. In each step that reads an earlier step's files, fill the `Drew on:` field: name each input file and what you took from it, such as the use case from the brief. The evidence check looks for each written file, a full read of each input in the consuming step, and each input named in `Drew on:`. A read proves you opened the file, not that you used it, so `Drew on:` has to say what you used.

Keep one docs branch, one worktree, and one docs PR for the whole run. Step 4 creates them, and every later step reuses them. An experiment run has its own branch and worktree, which `experiment-run` creates, and no PR.

Before step 1, copy `checklist-template.md` from this skill's folder to `.claude/sessions/<session-name>/checklist.md`, fill in its header, and replace every `<engine-pr>` with the PR number. Tick a step only after its skill has run and Frances has replied to the report, or, in an unattended run, after its evidence block has no ❌ you can't explain. Steps 6 to 8 don't wait for her reply in any run: tick each when its evidence block has no ❌ you can't explain. Under each step, link the files the step wrote. A skipped step stays unticked, with a `Skipped:` line under it giving the reason. If the run moves to a new session, add that session's ID to the `Claude Code session ID:` line, separated by a comma, so the evidence check reads every session's transcript. Until step 4 creates the worktree, keep the checklist and the briefs in the main checkout. Then move them into the worktree and commit them with the step 4 commit. Commit it again whenever a step is ticked. When Frances asks where the run stands, answer from the checklist.

## First — Check the Gemini login

The Gemini review step calls Gemini through Frances's gcloud login, which expires on a schedule her Workspace admin sets. Check it before anything else, so a run never stalls at the review:

```bash
scripts/gemini_review/login.sh check
```

If it prints `login: expired`, run `scripts/gemini_review/login.sh start` and give Frances the URL it prints. She signs in and pastes back the code the page shows; pass it on with `scripts/gemini_review/login.sh finish <code>`, which ends with `login: ok`. This stops for her even in an unattended run, before any other work. Never print a token. In an experiment run that skips the Gemini review step, skip this check too.

## Step 1 — Research the PR

**Reads:** the engine PR, its diff, and the docs it affects. **Writes:** `.claude/briefs/brief-<slug>.md` for each main affected page, where the slug is the page's file name without its extension.

Follow `.claude/skills/research-feature/SKILL.md` in full with the PR number and the hints, so the docs are written around a real customer need rather than around the diff. Then follow the "Identify affected docs" step of `update-docs-from-pr` (`.claude/skills/update-docs-from-pr/SKILL.md`) to find and read the docs the PR affects. Skip the "Fetch the PR and any related PRs" step of `update-docs-from-pr`, which the "Read the PR" step of `research-feature` covers, but read the diff (`gh pr diff`) too, because the report lists every changed parameter and default. Then find out where the change stands:

```
gh pr view <pr-number> --repo "$ENGINE_REPO" --json state,mergedAt,baseRefName,labels,files
gh pr list --repo "$DOCS_REPO" --state all --search "sensible#<pr-number>" --json number,title,state
```

Report research-feature's answers, with their source links and the sources that came up empty, then:
- Whether the change is merged into the engine's default branch, or is still in an open PR.
- What changed for users: new or changed parameters, behaviors, and defaults.
- The doc pages it affects, and whether a docs PR already covers it.
- The related engine PRs research-feature found, and what each means for the docs: behavior to hold back, or to note as changing.
- The brief for each page, by path.
- Any extractor directories under `extractors/` in the PR. Step 2 uploads these.

Write the research into the brief of each main page the PR affects, at `.claude/briefs/brief-<slug>.md`, as `CLAUDE.md` names briefs. If the brief exists, update it. If it doesn't, write it from `.claude/briefs/brief-template.md`, or, until that template exists, in the format of the other briefs in that folder. Add a `## Research` section for this PR, with research-feature's answers under `###` headings named as in its report, such as `### Related engine PRs`, their source links, and the sources that came up empty. Anonymize customers as research-feature requires, because the brief is committed. The drafting skills read the brief to decide who the page is for and what it covers. List each brief's path in the checklist's `Brief:` field.

## Step 2 — Upload the extractor

**Reads:** the briefs, for the use case. **Writes:** the settled config, `drafts/<pr-number>/<config-name>.json` in the main checkout.

Follow `.claude/skills/upload-pr-extractor/SKILL.md` with the PR number.

If the PR has no extractor directory with both a config and a golden PDF, adapt instead of stopping. Build a config from the PR's tests and Frances's feedback on step 1, pick a sample PDF with her that fits the use case step 1 found, and upload them with `scripts/upload_pr_extractor.py`.

Report the Sensible app URLs, and say whether the uploaded example matches step 1's use case. Frances works on the example in the app until she settles on a config. Her reply names that config: a file, a pasted config, or a document type and config name in her Sensible account. Save it to `drafts/<pr-number>/<config-name>.json` and list that path in the checklist's `Settled config:` field.

## Step 3 — Comment the example config

**Reads:** the settled config. **Writes:** `drafts/<pr-number>-example.md` in the main checkout.

Put the settled config from its file in a fenced `json` block in `drafts/<pr-number>-example.md` in the main checkout. Follow `.claude/skills/json5-commenter/SKILL.md` on that file. It adds only the canonical comments from the comment reference.

Report the commented config. Frances may change the comments. Repeat until she settles on them.

## Step 4 — Write the example page

<!-- rule: sensible-full-style-pass -->

**Reads:** the example draft and the briefs. **Writes:** the example page under `docs/`, in the worktree.

Create the docs branch and worktree as `CLAUDE.md` describes, then follow `.claude/skills/create-docs-example/SKILL.md`. Use the settled config and comments from step 3 rather than the extractor directory's config. Step 4 adds to step 3's comments and never replaces them: follow create-docs-example's guidance for a config that arrives already commented. Run the example on the same account as step 2, with `SENSIBLE_API_KEY`, rather than create-docs-example's default of `SENSIBLE_TEST_API_KEY`, because an example still in draft shouldn't add doc types and configs to the test account. Frame the example around the real-world use case in the brief rather than an invented scenario, and if step 1 marked the use case inferred, say so in the report. If Frances wants a standalone example page rather than an example section on an existing page, create the page in the docs area she names and add it to that area's `index.md`.

Write content only, as "Content first, style after the review" says: no full style pass, no Vale run on the page, and no Jev judge. Step 8 does them. Commit, push, and open the docs PR. List the source PR as `sensible-hq/sensible#<pr-number>` in the body, because `close-docs-pr` finds the PRs to relabel from these references.

## Step 5 — Draft the docs

<!-- rule: sensible-full-style-pass -->

**Reads:** the briefs. **Writes:** the changed pages under `docs/`, in the worktree.

Read `.claude/skills/update-docs-from-pr/SKILL.md` in full, then follow it from the step after the "Identify affected docs" step of `update-docs-from-pr`, in the step 4 worktree. It pushes to the open docs PR rather than opening a new one. Write content only, as in step 4: in the "Load guidance (required reads)" step of `update-docs-from-pr`, read only the template for a new page's type, and skip the "Style check before committing" step of `update-docs-from-pr`. Step 8 does both, after the review.

## Step 6 — Claude grades the draft blind

**Reads:** the changed pages. **Writes:** your iteration 0, which `draft_grade.py` saves to the private repo.

Follow the `claude` invocation of `.claude/skills/grade-draft/SKILL.md` with the docs PR number and iteration 0, on the commit step 5 pushed, and name that commit in the checklist's `Iteration 0 commit:` field. Gemini hasn't seen the draft yet, so this grade is blind. Don't stop for Frances: go on to step 7. Until she has graded in step 9, keep your grades out of every reply, the step's report included.

## Step 7 — Gemini review

<!-- rule: sensible-full-style-pass -->

**Reads:** each round's feedback file. **Writes:** each round's feedback file, `.claude/sessions/<session-name>/gemini-review-round-<k>.md`, which `review.py` writes, and your response to each failed round before the last, `gemini-review-round-<k>-response.md` beside it, in the worktree; the revision commits; your iteration `k` after each revision, which `draft_grade.py` saves; and Gemini's grades, which `review.py` saves.

Follow `.claude/skills/gemini-review/SKILL.md` with the docs PR and engine PR numbers. Gemini grades the draft on the same rubric as step 6, as an outside judge of content: it states each problem and what a fix must achieve, and leaves wording and house style to you and step 8. When a round fails, revise, answer every item by id, commit, grade the revision with grade-draft as iteration `k`, then run the next round. Write revisions as content, as in step 5; don't do the style pass here. The step ends only after a round passes or 3 rounds have run. Three is a hard cap: `review.py` refuses a fourth round, and no flag or setting raises it. It doesn't stop for Frances between rounds or after the last, even in an attended run, because she asked for the review to run on its own. Keep every grade out of every reply; `review.py` prints only pass or fail.

List each round's feedback file in the checklist's `Rounds:` field, each response in `Responses:`, and each of your iterations after the first, with its commit, in `Claude's iterations:`, or `none` if round 1 passed. Put each round's tool-call count and whether Gemini read the brief, from the feedback file's header, in `Gemini's investigation:`. Steps 8 to 12 can't proceed until this step's evidence is all ✅: each has a gate check on it, and the `Stop` hook blocks a reply while a started step's gate fails.

## Step 8 — Do the style pass

**Reads:** the changed pages, as the review left them. **Writes:** the styled pages and their commit, in the worktree; your final iteration, which `draft_grade.py` saves.

Read `style-pass.md` in this skill's folder in full when the step starts, and follow it. It does the full style pass `CLAUDE.md` requires, then Vale and the Jev judge, on every docs page the PR changes, commits and pushes the styled draft, and grades it with grade-draft as your final iteration. Don't stop for Frances: go on to step 9. Steps 9 to 12 also have a gate check on this step.

## Step 9 — Frances grades the final draft

**Reads:** nothing new; your guess draws on your reading in steps 6 to 8. **Writes:** your guess of her grades and her grades, which `draft_grade.py` saves to the private repo.

Read `.claude/skills/grade-draft/frances.md` in full and follow it with the docs PR number. Just before you ask her, save your guess of her grades. This step always stops for her, even in an unattended run, because her grades are the control and can't come from you. Until she has saved them, show her no grade of yours or Gemini's, and no summary of Gemini's feedback.

The final draft is the commit step 8 graded. After she has graded, if step 7's last round failed, show her the items still in dispute and ask whether to accept the draft as it stands or revise it, and record her answer in `Frances's decision on items still in dispute:`. If a round passed, write that none was needed. If she asks for a revision, make it, then run step 8's checks on the pages it changed before you push. Steps 10 to 12 also have a gate check on this step.

## Step 10 — Extract testable claims

**Reads:** the changed pages, at the commit Frances graded or later. **Writes:** the claim records, `scripts/doc-detective/testable-claims/pr-<docs-pr>-<feature>/`.

Follow `.claude/skills/extract-testable-claims/SKILL.md` with the docs PR number and the engine PR number. Frances picks the claims to test.

## Step 11 — Add tests

**Reads:** the claim records. **Writes:** the tests in the changed pages, and the test report.

Follow `.claude/skills/add-doc-tests/SKILL.md` for the claims Frances picked, and push the tests to the docs PR. Tests go in as markup in comments, so they leave the styled prose alone. If a test needs a prose change, run step 8's checks on that page before you push, and say in the report that the graded text changed.

## Step 12 — Hand off for merge

**Reads:** the checklist. **Writes:** nothing; `close-docs-pr` writes its results after the merge.

Report the docs PR URL, the checklist, and anything still open. Frances reviews and merges the PR herself.

When she says she has squashed and merged it, follow `.claude/skills/close-docs-pr/SKILL.md` with the docs PR number.

## Step 13 — Report the effort

**Reads:** the docs PR. **Writes:** the effort record, which `effort.py` saves to the private repo.

When Frances says she's done with post-merge edits, follow `.claude/skills/effort-report/SKILL.md` with the docs PR number, and save her check of the numbers. Its post-merge window is 7 days. If she asks for the report sooner, run it, and leave this step unticked until a rerun after the window closes.
