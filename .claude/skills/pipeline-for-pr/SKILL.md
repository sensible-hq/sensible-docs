---
name: pipeline-for-pr
description: Take one sensible-hq/sensible engine PR from research to a tested docs PR by running the docs skills in order, stopping for Frances's review after each step. Research the PR, upload its extractor, comment the example config, write the example page, draft the docs, grade the draft, extract testable claims, add tests, then, after the merge and her post-merge edits, report the effort the PR took. Invoke when Frances asks to run the pipeline, or to take an engine PR "all the way" or "end to end".
argument-hint: <engine-pr-number> [hints about affected doc areas or related PRs]
disable-model-invocation: true
---

Repos and paths come from environment variables in `.claude/settings.json`: `$DOCS_REPO`, `$DOCS_DIR`, `$ENGINE_REPO`, `$APP_REPO`, `$SOURCE_LABELS`. See `.claude/repos.md`.

This skill runs other skills in order. It adds no writing rules of its own: each step follows the named skill's `SKILL.md` and its rules. Run a step by reading that file in full and following it, because most of these skills can't be invoked from another skill. Read a step's skill files when the step starts, not ahead of it, because the evidence check opens a step's window at that read and closes the previous step's window there. When this skill names a step of another skill, it names the step by its heading, because step numbers change.

Parse **$ARGUMENTS** as follows:
- **First token**: the engine PR number.
- **Remaining text** (optional): hints about the affected doc areas or related PRs. Pass them on to every step that takes hints.

## How the steps hand off

Stop after every step. Report what the step produced and what Frances should check, then wait for her to reply. Her reply is input to the next step: carry her corrections forward, and don't start the next step until she says to. She can skip a step or jump to one by name. An unattended run, described below, doesn't stop.

End every step's report with its evidence block, which a script writes rather than you:

```
python3 scripts/pipeline/step_evidence.py --checklist <checklist>
```

It checks the current step, the first one neither ticked nor skipped, against `evidence.yaml` in this skill's folder: that you read the step's skill files in full, ran its commands and searches, produced its files and commits, and filled its checklist fields. Only what happened between the step's start and the next step's start counts. Each line links to the transcript line, file line, or commit that proves it. Paste the block verbatim. If a line is ❌ or ⚠️, explain it after the block, and don't edit the block. Add `--step N` to check another step. A step that hasn't started gets a one-line status instead of a block.

The `Stop` hook `.claude/hooks/pipeline_evidence_gate.py` runs the same check and won't let a turn end until the reply has carried the block of the current step, once it has started, and of every step ticked since the last block shown. So a step can't be reported without its evidence.

## Unattended runs

Frances may start a run, or switch one, to unattended, for example by saying she won't be monitoring and you should make your own decisions. Set the checklist's `Run mode:` line to `unattended`, followed by what she said, quoted. Set it back to `attended` when she says she's back. In an unattended run:
- Tick a step when its evidence block shows no ❌ that you can't explain, rather than after her reply.
- Under the step, where her reply would go, record each decision you made in her place and why, such as the config you settled on or the comments you kept.
- Go on to the next step without stopping. Every step's report and evidence block still goes in the reply, so a turn that finishes several steps ends with each of their blocks.
- Still stop for step 6's grades, which only she can give, and before step 9's merge, which she does herself. Also stop before anything the repo's rules say needs her word, such as a missing test key or a rule pair to settle.

Everything else stays the same: each step follows its skill in full, the evidence check and the `Stop` hook work as in an attended run, and a skipped step still gets its `Skipped:` line.

Keep one docs branch, one worktree, and one docs PR for the whole run. Step 4 creates them, and every later step reuses them.

Before step 1, copy `checklist-template.md` from this skill's folder to `.claude/sessions/<session-name>/checklist.md` and fill in its header. Tick a step only after its skill has run and Frances has replied to the report, or, in an unattended run, after its evidence block has no ❌ you can't explain. Under each step, record what the step produced. A skipped step stays unticked, with a `Skipped:` line under it giving the reason. If the run moves to a new session, add that session's ID to the `Claude Code session ID:` line, separated by a comma, so the evidence check reads every session's transcript. Until step 4 creates the worktree, keep the checklist in the main checkout. Then move it into the worktree and commit it with the step 4 commit. Commit it again whenever a step is ticked. When Frances asks where the run stands, answer from the checklist.

## Step 1 — Research the PR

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
- Any extractor directories under `extractors/` in the PR. Step 2 uploads these.

Record the research in the checklist, with customers anonymized as research-feature requires, because the checklist is committed.

## Step 2 — Upload the extractor

Follow `.claude/skills/upload-pr-extractor/SKILL.md` with the PR number.

If the PR has no extractor directory with both a config and a golden PDF, adapt instead of stopping. Build a config from the PR's tests and Frances's feedback on step 1, pick a sample PDF with her that fits the use case step 1 found, and upload them with `scripts/upload_pr_extractor.py`.

Report the Sensible app URLs, and say whether the uploaded example matches step 1's use case. Frances works on the example in the app until she settles on a config. Her reply names that config: a file, a pasted config, or a document type and config name in her Sensible account.

## Step 3 — Comment the example config

Put the settled config in a fenced `json` block in `drafts/<pr-number>-example.md` in the main checkout. Follow `.claude/skills/json5-commenter/SKILL.md` on that file. It adds only the canonical comments from the comment reference.

Report the commented config. Frances may change the comments. Repeat until she settles on them.

## Step 4 — Write the example page

Create the docs branch and worktree as `CLAUDE.md` describes, then follow `.claude/skills/create-docs-example/SKILL.md`. Use the settled config and comments from step 3 rather than the extractor directory's config. Step 4 adds to step 3's comments and never replaces them: follow create-docs-example's guidance for a config that arrives already commented. Run the example on the same account as step 2, with `SENSIBLE_API_KEY`, rather than create-docs-example's default of `SENSIBLE_TEST_API_KEY`, because an example still in draft shouldn't add doc types and configs to the test account. Frame the example around step 1's real-world use case rather than an invented scenario, and if step 1 marked the use case inferred, say so in the report. If Frances wants a standalone example page rather than an example section on an existing page, create the page in the docs area she names and add it to that area's `index.md`.

Before committing, do the full style pass `CLAUDE.md` requires for a docs change. Commit, push, and open the docs PR. List the source PR as `sensible-hq/sensible#<pr-number>` in the body, because `close-docs-pr` finds the PRs to relabel from these references.

## Step 5 — Draft the docs

Read `.claude/skills/update-docs-from-pr/SKILL.md` in full, then follow it from the step after the "Identify affected docs" step of `update-docs-from-pr`, in the step 4 worktree. It pushes to the open docs PR rather than opening a new one. Its style check runs Vale and the Jev judge; before committing, also do the full style pass `CLAUDE.md` requires, as in step 4. The evidence check looks for the pass's reads in both steps.

## Step 6 — Grade the draft

Follow `.claude/skills/grade-draft/SKILL.md` with the docs PR number: grade the draft yourself, blind, then ask Frances for her grades and save them. This step stops for her even in an unattended run, because her grades are the control and can't come from you. Until she has saved hers, keep your grades out of every reply, the step's report included.

## Step 7 — Extract testable claims

Follow `.claude/skills/extract-testable-claims/SKILL.md` with the docs PR number and the engine PR number. Frances picks the claims to test.

## Step 8 — Add tests

Follow `.claude/skills/add-doc-tests/SKILL.md` for the claims Frances picked, and push the tests to the docs PR.

## Step 9 — Hand off for merge

Report the docs PR URL, the checklist, and anything still open. Frances reviews and merges the PR herself.

When she says she has squashed and merged it, follow `.claude/skills/close-docs-pr/SKILL.md` with the docs PR number.

## Step 10 — Report the effort

When Frances says she's done with post-merge edits, follow `.claude/skills/effort-report/SKILL.md` with the docs PR number, and save her check of the numbers. Its post-merge window is 7 days. If she asks for the report sooner, run it, and leave this step unticked until a rerun after the window closes.
