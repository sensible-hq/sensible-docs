# Design: step evidence for pipeline-for-pr

## Problem

`pipeline-for-pr` stops after each step for Frances to review. Its steps run other skills, and an agent can skip a step, or skip reading the skill it was told to follow, and still write a confident report. Frances can't tell from the report alone.

## Decision

A script, not the agent, checks each step's evidence and writes it into the handoff report. A `Stop` hook makes the report carry that evidence before the turn can end.

Asking the agent to inspect its own logs was rejected. The agent that skipped a step is the same one that would skip or misread the check, so its account of the log proves nothing new.

## What counts as evidence

Each step lists its checks in `.claude/skills/pipeline-for-pr/evidence.yaml`. A check is one of these kinds:

| Kind | Passes when | Link it gives |
|---|---|---|
| `read` | The session transcript shows the file read in full during the step: a `Read` of the path with no `offset` or `limit`, partial `Read`s of it that together cover every line of the file as it is in the repo now, a `cat`, `less`, `more`, or `bat` of it as a shell command (a shell glob such as `.claude/style-guide/*.md` names every file it matches), or, for a skill file, a `Skill` call naming it. A `sed -n`, `head`, `grep`, or partial `Read` that leaves lines unread doesn't count, because it saw only part of the instructions. A glob `path` needs every matching file read. A `read` of one of the step's skill files opens the step's window; one with `opens_window: false` or a glob `path`, such as the style guides, doesn't. | Transcript `file:line` of the read that finished the file, with the time |
| `bash` | A `Bash` command matching a pattern ran during the step. The pattern is matched against the part of the command that runs: heredoc bodies and comments are removed, and quoted strings that span lines, the arguments of `echo`, `printf`, `grep`, and `rg`, and the values of options that take prose or code, such as `-m`, `--body`, and `python3 -c`, are blanked. A shell's `-c` argument, as in `bash -ic '...'`, is scanned as a command. | Transcript `file:line`, with the start of the command, unless `show_command: false` hides it, as for Claude's blind grades in step 6 |
| `tool` | Calls to any other tool, such as a Notion or Slack MCP search, ran during the step: the tool's full name matches `name`, its input as JSON matches `input` if one is given, and there are at least `min` calls with distinct inputs (default 1). Repeating a call with the same input doesn't count again, so `min: 2` means 2 phrasings. | Transcript `file:line` of the first call, with the count |
| `file` | A file matching a glob exists, and contains a pattern if one is given. | The file's `path:line` at the first match |
| `commit` | The docs branch has a commit touching a path, made during the step. | The commit hash and subject |
| `pr_body` | The docs PR body matches a pattern. Needs `gh` and the network. | The PR URL |
| `cites` | The step's `Drew on:` checklist field names each of its input files, by file name. | The checklist `path:line` of the field |
| `checklist` | Every field under the step in the checklist has a value. | The checklist `path:line` of each empty field |
| `review_rounds` | The Gemini review's round files in the checklist's folder show a finished review: rounds numbered from 1, each with a feedback file; each failed round before the last allowed one, the third, a cap the checker holds as a constant, answered by a response file with a `Changed:` and a commit, or a `Disagree:` and a reason, under every feedback id; a docs commit between each failed round's reviewed commit and the next round's; and an end, either a passing last round or a failed last allowed round. Its detail gives the round count, not pass or fail, which Frances shouldn't see before she grades. | The last round's feedback file |
| `regrades` | For each round `k` that has a round `k + 1`, a command matching `pattern`, with `{iteration}` filled in as `k`, ran in the step's window between the two rounds' `Reviewed at:` times: Claude's grade of the revision, `draft_grade.py claude ... --iteration k`. The command isn't shown, because it carries grades. | The transcript `file:line` of the last grade |
| `run_marker` | The docs branch's worktree holds the experiment marker for the checklist's run, with its label, docs PR, and skips on purpose, or, in the main run, no marker. See "Experiment runs" below. | The marker file |
| `gate` | Every check of an earlier step, `step`, passes, or that step is skipped, with its reason shown. A later step can't proceed until then; see "The gate" below. | The gated step's line in the checklist |

Paths and patterns take placeholders: `{engine_pr}`, `{docs_pr}`, and `{branch}` from the checklist header, and `{field:Name}`, each path in backticks in the checklist field with that name. A `file` check's `root` is `main`, `worktree`, or `any`, which looks in the worktree, then the main checkout, for files that move into the worktree at step 4, such as the briefs.

A check passes, fails, or is **unverified**: its inputs don't exist yet (no docs PR number before step 4) or `gh` failed. Unverified is shown, never counted as a pass. In an experiment run, a check can also be **skipped on purpose**, shown as ⏭️ with its reason, which counts as a pass; see "Experiment runs" below.

## Handoffs

Steps hand off through files. Each step in the skill has a **Reads:** line and a **Writes:** line, and its checklist field lists each file it wrote, so the checklist is an index of the run's files. Step 1 writes the research into the user brief of each main page, `.claude/briefs/brief-<slug>.md`, which the drafting skills read once sensible-docs#712 merges. Step 2 writes the settled config, step 3 the example draft, step 4 the example page, step 5 the changed pages, step 7 the Gemini review's feedback and response files, step 8 the styled pages, and step 10 the claim records. The grades of steps 6 to 9 go to the private repo, not to files on the branch.

Three checks prove a handoff: a `file` check that each written file exists, a `read` check that the consuming step read each input in its own window, and a `cites` check that the consuming step's `Drew on:` field names each input. A read proves the file was opened, not that it was used, so `Drew on:` also says what the step took from each file, for a reviewer to judge. The checker can't judge that.

Steps 4 and 5 commit content only, and the Gemini review revises it. Step 8, the style pass, comes after the review, so a review's changes never skip the style work, as they did in the sensible#3609 rerun: it checks the full style pass `CLAUDE.md` requires, a read of every `.claude/style-guide/*.md` file, of `.claude/preferences/editorial-preferences.md`, and of `.claude/skills/revise-doc-style/SKILL.md`, then a Vale run on the pages, the Jev judge, a docs commit, and Claude's grade of that commit. The reads show the guides were opened, not that each rule was applied. Step 8's window opens at `.claude/skills/pipeline-for-pr/style-pass.md`, which only step 8 reads, rather than at `revise-doc-style`, so a read of a style file during the review can't open step 8 early and end step 7.

## Order

Transcript and commit checks only count entries from the step's own window. The window opens at the first full read of the step's skill that comes after the previous step's window opened; for a read in parts, at the first part. A step that follows more than one skill, like step 1 with `research-feature` and `update-docs-from-pr`, lists a `read` check for each; its window opens at whichever is read first, and each must be read in the window. So step 5's read of `update-docs-from-pr/SKILL.md` can't be satisfied by step 1's read of the same file.

The window closes where the next step that has started opens its window. Without the close, research done during step 5 passed step 1's checks, and in the sensible#3557 run a step 4 commit was credited to step 5. Commits are placed in a window by their commit time. Only steps up to the current one, the first neither ticked nor skipped, can close a window: steps after it haven't been reached on the checklist, and step 1's read of `update-docs-from-pr` mustn't open step 5 and end step 1.

A step has **started** when it's ticked, when its window has opened, when it has no skill file to read (step 12, the handoff), or when a checklist field the template leaves empty has been filled. A step that hasn't started gets a one-line status, `Step N hasn't started: …`, instead of a block of ❌ lines, and the checker exits 0. The filled-field rule keeps a step whose skill was never read from passing as not started once the agent records it as done.

## The grading steps, the Gemini review, and the gates

Steps 6 to 9 grade the draft in the order `design/gemini-review/design.md` describes: Claude blind (step 6, iteration 0), Gemini's review with Claude's grade of each revision (step 7), the style pass with Claude's grade of the styled draft as its last iteration (step 8), and Frances last (step 9). Steps 6 to 8 don't stop for Frances; step 9 always does.

Step 6's evidence is a read of `grade-draft/SKILL.md` and the `draft_grade.py claude <docs-pr> ... --iteration 0` command, shown without its text. Step 7's is the `review.py` command, matched on the command that ran, each round's feedback file in the `Rounds:` field and a full read of it, a `review_rounds` check of the files, and a `regrades` check that Claude graded each revision before the next round. Steps 7 and 8 read `grade-draft/SKILL.md` again for each re-grade; that doesn't move a window, because step 6's window opened at its own first read, step 8's opens at `style-pass.md`, and step 9's at `grade-draft/frances.md`, which only step 9 reads. Step 8's grade is a `draft_grade.py claude <docs-pr> ... --iteration k` command with `k` above 0, shown without its text. Step 9's evidence is the read of `frances.md`, the `draft_grade.py guess` command, shown without its text, and the `draft_grade.py frances` command.

Three steps gate the steps after them. Steps 8 to 12 each start with a `gate` check on step 7, steps 9 to 12 also have one on step 8, and steps 10 to 12 one on step 9, so their blocks show ❌ while any gated step's evidence fails. The `Stop` hook also blocks every stop while a step with a failing gate has begun: the current step once it has started, or a later step whose skill was read or whose fields were filled without the gated step being ticked. Showing the block doesn't clear the gate, as it does for a missing block; finishing the gated step does. As with every `Stop` block, the hook lets the second stop of a turn through, so a run that needs Frances can stop and say so. A step skipped with a `Skipped:` reason passes the gate, and the reason shows in the block; the pipeline tells Claude never to skip steps 7 to 9 on its own.

## Experiment runs

An experiment run, which the `experiment-run` skill sets up, re-runs the pipeline on a PR that already has a main run, with its own branch, worktree, and checklist, and its records apart from the main run's. Its checklist names its label on an `Experiment run:` line and lists its controls under `Skipped on purpose:`, one `- <what>: <reason>` line each, before step 1. The checker reads both, and honors the skips only when the label is set, so a main run can't skip a step as a control.

- **A step skipped on purpose**, `step 7`, counts as skipped: it isn't the current step, a `gate` on it shows ⏭️ with the reason, and `--step 7` gives one ⏭️ line. Claude still can't skip steps 7 to 9 on its own: only Frances chooses an experiment's skips.
- **A resource skipped on purpose**, such as `vale`, or `step 8 vale` for one step, matches the checks that carry that `resource:` in `evidence.yaml`. Each shows ⏭️ with the reason instead of running. The resources are notion search, slack search, full style pass, vale, and jev judge. A name that matches no check changes nothing, so a typo shows as the check's ❌.
- **`run_marker` checks**, in the steps that save grades, prove the scripts saved to the checklist's run. The scripts take the run from the marker in the worktree they run in, so the check reads `.claude/experiment-run.json` in the docs branch's worktree: in an experiment run it must exist and name the checklist's label, docs PR, and skips on purpose; in the main run there must be none. The checker doesn't look at the commands: no command carries a run label.
- **`experiment_skip` checks** don't apply to an experiment run, and show ⏭️ with the reason given. Step 4's `pr_body` check is one: an experiment pushes its branch and opens no PR.

The checklist's `Docs PR:` is the main run's docs PR, because the records are kept under its number, and `Docs branch:` is the experiment's branch, so `commit` checks and the worktree come from the run's own branch.

## The hook

`.claude/hooks/pipeline_evidence_gate.py` runs on `Stop`:

1. Finds this session's pipeline checklist: a `.claude/sessions/*/checklist.md` in the main checkout or any worktree, headed `# Checklist: pipeline for sensible#…`, whose `Claude Code session ID:` line lists this session. No checklist means this isn't a pipeline session, and the hook does nothing.
2. Finds the steps the reply has to report: every ticked step after the highest step whose block has appeared in an assistant message, then the current step, the first step that isn't ticked and has no `Skipped:` reason, if it has started. A current step that hasn't started needs nothing.
3. Runs the checker on each and builds its evidence block, which ends with an `evidence-id: step N · <hash>` line. The hash covers the results, so it changes when the evidence changes.
4. Passes if an assistant message in the transcript, or the hook input's `last_assistant_message`, already contains each whole block, with whitespace normalized. Otherwise it blocks the stop and hands the agent the missing blocks to paste verbatim. A block with any line changed doesn't match, so an edited ❌ still blocks.

In an attended run, a step's block is shown while it's the current step, before Frances replies and it's ticked, so the hook finds no ticked steps to ask for. In an unattended run, several steps finish and are ticked in one turn, and the hook asks for the block of each one the reply hasn't carried yet.

Requiring the block once per evidence state, rather than on every stop, keeps side questions cheap: once Frances has seen the evidence, a reply about something else isn't blocked. When the evidence changes, the next stop shows it again.

It also blocks while a step that has begun has a failing `gate` check, as "The grading steps, the Gemini review, and the gates" describes.

Following Claude Code's guidance for `Stop` hooks, the hook lets the turn end when `stop_hook_active` is set, so a turn that can't comply doesn't loop. By then the agent has been told once, and a report without the block is easy to spot.

## Other workflows: the changelog

The monthly changelog run uses the same checker and hook. Its checklist, from `.claude/skills/changelog/checklist-template.md`, is headed `# Checklist: changelog <month>-<year>`, and its checks are in `.claude/skills/changelog/evidence.yaml`. The header picks the spec: `step_evidence.py` keeps a list of workflows, each with its header, its `evidence.yaml`, and the header value it fills in paths, `{engine_pr}` for the pipeline and `{month}`, such as `december-2026`, for the changelog. The hook finds either kind of checklist and names the workflow in its message.

Two `file` options came with it, because a release-notes body has to show a disposition on every PR, where ReadMe would hide a comment:
- `lacks`: a pattern no line of the file may match, such as `{/*` or `<!--`.
- `every`: `lines` and `match`; each line matching `lines`, such as a bullet ending in a PR number, must also match `match`. The failing line is the link.

Step 6, the final proofread and link check, runs only when Frances says she's ready, and its window opens at `.claude/skills/changelog/final-steps.md`, which no other step reads. Its checks are the scripts it runs: the pull of the live page, Vale, `check_links.py`, and `push_changelog.py`, which refuses to write over a page Frances changed after the pull.

A changelog run works in the main checkout, so its `file` checks use the main root. Subagents' transcripts aren't read, so a run that delegates drafting still needs the main session's reads of the style files.

## Limits

- A `read` check proves a file was opened, and a `cites` check proves the step named it. Neither proves the step used what's in it.
- A step's window opens at the first read of its skill file. Reading a later step's skill ahead of time opens that step early and ends the current step's window, so the pipeline tells the agent to read a step's skill when the step starts.
- A read in parts is measured against the file's current line count. If the skill file has changed since the run, an old read in parts may no longer cover it.
- A shell loop such as `for f in .claude/style-guide/*.md; do cat "$f"; done` doesn't count as reading the files, because `cat "$f"` names no file. `cat .claude/style-guide/*.md` does.
- A ticked step counts as reported once any later step's block has been shown, even if its own block was skipped before this rule existed.

- The checks prove a step's skill was opened and its outputs exist. They don't prove each instruction inside the skill was followed. Add checks inside a skill only where skips actually happen.
- A pipeline that spans sessions needs each session ID on the checklist's `Claude Code session ID:` line, separated by commas, or earlier steps show as missing.
- The `read` check matches shell commands by pattern. A command that only mentions `cat <skill path>` inside a string, after a `;`, `&&`, `|`, or `(`, still counts as a read. Writing such a string is rare outside work on this checker itself.
- The checker finds transcripts by session ID under `~/.claude/projects/`. Claude Code's transcript format isn't a published contract, so a format change shows every transcript check as ❌. That fails safe: the report shows missing evidence, never false evidence.
- Step 1's `gh search` checks need the repo in the same command, by name or as `$APP_REPO` or `$ENGINE_REPO`. A repo held in another shell variable doesn't count, so the search shows as ❌. A `gh search` at the start of a line inside a heredoc still counts.
- The `pr_body` check needs `gh` and the network. Without them it's ⚠️ unverified.
- A `bash` check reads the shell text, not what ran. A script run from Python code in a heredoc, such as an `importlib` load of `upload_pr_extractor.py`, doesn't count, and shows ❌. A script named in a single-line quoted argument of a command that isn't in the blanked list, such as `sed -n 1p "score_claims.py"`, still counts. Single-line quoted arguments are kept because paths in this repo have spaces. Before the heredoc fix, 59 commands in past transcripts matched a `bash` check only through text that didn't run, such as the README heredoc that passed "Scored the claims" in the sensible#3557 run.
- The Gemini review's `review_rounds` and `regrades` checks read the round files, which Claude could edit, and `regrades` finds a command, not a saved grade. `review.py` writes the feedback files and refuses a round that breaks the protocol, and the private record holds Gemini's own copy, so an edited file disagrees with the record, and `review.py` and `draft_grade.py` refuse grades out of order from the record itself. The checker doesn't compare them, because the record is in the private repo.
- The style pass's `commit` check needs a docs commit in step 8. A content-only draft always has style work left, so the check assumes one; a pass that changes nothing shows ❌ and holds the later steps' gates.
- Nothing checks that Frances graded the commit Claude's last iteration graded. `frances.md` tells Claude to grade any later commit first.
