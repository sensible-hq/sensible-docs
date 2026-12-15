# Effort report: design

## TL;DR

- **What it measures:** how much Frances put into one docs PR, from the first prompt to the edits after merge: the prompts she typed, the PR comments she wrote, her hand commits, and her edits to the same pages on `v0` after the merge.
- **Size and kind:** each prompt and comment has a word count and a kind: correction, new request, question, go-ahead, or unrelated. Code sorts the plain cases, such as "a" or "go ahead", and Jev answers five yes-or-no questions on the rest.
- **The check:** after each report, Claude guesses the PR's effort as a t-shirt size (S, M, L, or XL) and says what drove the guess, and Frances gives her own size. The counts miss most of the judgment a PR took: decisions made in conversation, scope that changed, and days between sessions. The gap between the two sizes, across PRs, is the test of both the counts and the guess, the way the hand-labeled hunks test `classify.py`. Records from before the sizes keep her about-right, more, or less answer.
- **Satisfaction:** her satisfaction with the whole experience, from 0 to 1, where 0.7 passes; see "Satisfaction".
- **Feature difficulty:** a second t-shirt size, for how hard the feature itself was, apart from the work with Claude. Claude guesses it too, and Frances gives both sizes in one answer. Read together, the two separate a hard feature from a hard collaboration; see "Feature difficulty".
- **Claim coverage:** the percent of the PR's claims, as `extract-testable-claims` listed them, that an evidence record or a page test checks.
- **Where:** `scripts/docs_pr_metrics/effort.py`, run by the `effort-report` skill, which is step 9 of `pipeline-for-pr`. It reports on tooling PRs too, sized in lines; see "Tooling PRs". Records stay on her machine in `~/.claude/docs-effort/`.

Builds on the docs PR metrics (`.claude/sessions/metrics/design.md`), which count committed revisions only. That design names session back-and-forth as the largest thing it can't see. This tool measures it for one PR at a time.

## Sources

| Source | How it's found | Counted as |
|---|---|---|
| Prompts | Transcripts in `~/.claude/projects/*/`, user turns with `origin.kind == "human"` | count, words, kind |
| Shell commands | `<bash-input>` turns in the same sessions | count |
| PR comments | Inline comments, review bodies, and general comments by the PR's author account | count, words, kind |
| Hand commits | Commits on the PR branch that the docs bot didn't author and that carry no Claude co-author trailer (`metrics.Git.commits`). From 2026-12-03, Claude Code sessions author commits as the bot. | commits, doc lines |
| Post-merge edits | First-parent commits on `v0` within 7 days of the merge that touch the PR's doc files | commits, lines |
| Follow-up PRs | Squash merges in the same window that touch those files | listed as candidates, with lines |

### Which session turns belong to the PR

Claude Code writes a `pr-link` record into a session whenever the session's current PR changes. A session that links the PR counts, and its turns split at each link: a turn belongs to the latest PR linked at or before it, and turns before the first link belong to the first PR linked. A session that recorded no link but whose ID appears in a checklist or `.claude-session` file in the PR counts whole.

Only turns Frances typed count. Hook feedback, skill text, task notifications, auto-continue after a usage limit, and tool results all arrive as user turns, but their `origin` isn't `human`. An interrupt with no text isn't counted.

### Comments Claude posted under her account

Claude replies to review comments with her GitHub token, so every comment has her login. A comment counts as Claude's when it starts with a known reply form ("Fixed in <sha>", "**Doc-test evidence**"), or when its first 80 characters appear in a string Claude sent in a tool call in one of the PR's sessions. On #857 this separated 16 comments she wrote from 16 Claude replies.

### Post-merge edits

Edits Frances makes in the ReadMe editor sync to `v0` as direct commits named `Updated "<page>" in docs`. Any direct commit in the window counts, except one Claude made: bot-authored or with Claude's trailer. Squash merges of other PRs are listed as follow-up candidates rather than counted, because a later PR on the same page can be unrelated work.

## Kinds

| Kind | Decided by | Rule |
|---|---|---|
| go-ahead | code | A plain approval ("go ahead", "ok", "yes please"), option picks ("a", "Q3 b", "1. a 2. c"), or a pointer to comments counted elsewhere ("more comments"). |
| unrelated | code | The message opens by saying it's unrelated. |
| unrelated | Jev | `unrelated` ≥ 0.7. |
| correction | Jev | `corrects` ≥ 0.7. |
| new request | Jev | `asks_new_work` ≥ 0.7. |
| question | Jev | `asks_question` ≥ 0.7. |
| go-ahead | Jev | `approves` ≥ 0.7. |
| go-ahead | Jev and code | Otherwise unsettled, opens with an option pick ("a, but follow the skill"), and `corrects` < 0.5. |
| unsettled | Jev | Every other combination. Still counted in the totals, and listed in the report. |

Rules apply top to bottom. Jev sees the PR title, the message, and the last 2,000 characters of Claude's reply before it; for a comment, the diff lines it's attached to. Unrelated items are left out of the totals and counted in a line of their own. The questions are in `QUESTIONS` in `effort.py`. The model is pinned to `jev-1.14.0`, and every response is recorded in `~/.claude/docs-effort/jev-recordings/`, so `--replay` reruns a report without calling the API.

On #857, 47 prompts: 10 corrections, 12 new requests, 10 questions, 10 go-aheads, and 5 unsettled. 2 were left out as unrelated. All 16 comments sorted, 12 of them as corrections.

## Claim coverage

The share of the PR's claims that a test checks. The denominator is the claims list `extract-testable-claims` saves to `scripts/doc-detective/testable-claims/pr-<N>-<feature>/claims/`: every claim split from the docs change, and Jev's scores, where `test` marks the ones worth testing. The report gives both percentages.

A claim counts as tested if it has an evidence record in that folder, or a page test checks it. Page tests count when the PR adds them, or a commit on `v0` adds them to the PR's pages within the 7-day window. Tests often come in a follow-up PR: #825's page test came in #840. A table test counts one claim per row.

Records and tests aren't matched to the claims one by one, so the count can include a test of a claim the list doesn't have. The percentage is capped at 100. Before 2026-12-02 the skill saved the list only for some PRs: #825 has it and #858 doesn't. Without the list, the report says the coverage is unknown and still gives the number tested.

On #857: 6 tested (5 records, 1 page test) of 19 claims is 32%, and 40% of the 15 worth testing. On #825: 4 of 13 is 31%, and 50% of 8.

## Tooling PRs

A PR that changes no file under `docs/` or `reference/` is a tooling PR: skills, scripts, hooks, settings, design docs. In the two weeks to 2026-12-03, 26 of 33 merged PRs were tooling. Prompts, comments, and hand commits count the same way for both kinds. Three things differ:

- **Size** is lines changed, from `git diff --numstat`, split into code and config, and prose such as skills and design docs. Generated files don't count: Jev recordings, fixtures, saved reports, `TEST-MATRIX.md`, binaries, and any file whose first 800 characters say it's generated or not to be edited by hand. Neither does bookkeeping nearly every PR touches: `.claude/settings.json`, `.claude-session`, and session checklists. #850 changed 15,000 lines, most of them Jev recordings; it counts as 915.
- **Rework** replaces post-merge edits. For each PR merged within 7 days that touches the same files, it counts the lines this PR added that the follow-up changed or removed, with the docs PR metrics' rule (`fix_overlap`: lines of at least 15 characters with a letter, matched after normalizing). A follow-up that only adds beside this PR's code isn't rework. On #869, #870 changed 17 of its lines and #872 changed 2.
- **No claim coverage**, because a tooling PR makes no docs claims.

The ratios use the PR's own unit: words typed per line changed, and corrections per 1,000 lines. Compare them only between PRs of the same kind. The list sorts by kind for that reason.

## Size of the PR

Each record carries the size of the update readers got: words added plus words removed on the PR's doc pages at merge, from a word-level diff, so a reworded word counts once each way and whitespace changes count as nothing. Code blocks count, because examples are published too. The list view divides by it: the words Frances typed per word changed, and corrections per 1,000 words changed. Post-merge edits are measured in words changed the same way.

## Feature difficulty

The effort size measures the work with Claude, so on its own it can't tell an XL caused by a hard feature from an XL caused by a bad draft. A second size rates the feature: complex, hard to understand, touching many other docs or product areas, or poorly specified. Effort that runs high against an easy feature points at the tooling; effort that tracks difficulty is expected.

- **Scale:** S, M, L, XL, like the effort size, so the two read side by side and the answer is two letters. The skill's table defines each size by pages touched, new concepts, and how much digging the behavior took.
- **Drivers:** optional, from a fixed list: `complex`, `hard-to-understand`, `broad-impact`, `underspecified`. A fixed list can be counted across PRs; her reason goes in the note, as for the effort size.
- **Fields:** `feature_guess` (size, why, drivers) and `feature_verdict` (size, drivers), next to `guess` and `verdict`. The verdict's note covers both of her sizes. Records from before the rating load without the fields, and show none yet.
- **Blind order:** `effort.py verdict <pr> <effort> <feature> "<note>"` refuses until both guesses are saved, so neither guess can follow her answer. The one-size form `verdict <pr> <size> "<note>"` still works without the guesses, for older records.
- **Runs:** the fields live in the same record, so an experiment run's ratings go to its own record like its other fields.

Claude's guess comes from the engine PR, its research, and the pages changed, which is thinner evidence than the report gives for the effort guess. Expect the feature guess to miss more often at first.

## Satisfaction

The sizes say how much the PR took, not whether the pipeline was worth it. Frances also gives her satisfaction with the whole experience, at the end of the pipeline, so a run that took little effort but felt bad, or a big one that felt fine, shows up.

- **Scale:** a number from 0 to 1, where 0.7 or above passes. `effort.py` refuses anything outside 0 to 1.
- **No guess:** Claude doesn't guess it. It's her judgment of the experience, which Claude has no evidence for beyond the counts already in the report.
- **Field:** `satisfaction` (score), given with `verdict <pr> <size> [feature-size] [note] --satisfaction <0-1>`. The verdict's note covers it too. A later verdict without it keeps the one saved, and a rerun keeps it like the other ratings.

## Size

Words, counted as runs of non-space characters. Words are a stand-in for effort. A 5-word correction can take longer to work out than a 100-word request, which is the reason for the kind column and for Frances's check.

## Storage

One JSON record per PR in `$DOCS_EFFORT_DIR/records/pr-<N>.json`, which sensible-docs points at `docs-effort/` in a clone of the private repo `fscelliott/sensible-docs-private` (the default is `~/.claude/docs-effort`): the tallies, each item with its text and Jev's answers, the sessions used, and Claude's guesses and her sizes for both effort and feature difficulty. The records quote her prompts, and this repo is public, so they stay out of it. The measure is local in any case, because transcripts exist only on the machine that ran the session. A rerun replaces the record and keeps every guess and size. After every save the script commits and pushes the store, so the records have a copy off this machine, and it refuses to write into a clone whose GitHub repo isn't private.

## Not counted

- Time: reading drafts, testing in the app, and thinking between prompts.
- Sessions on another machine, and transcripts older than the retention period (365 days, `cleanupPeriodDays`).
- Prompts in a session that never linked the PR and isn't named in a committed checklist.
- Effort on the follow-up PRs themselves, which get their own report.
- Edits after the 7-day window.
