# Checklist: pipeline step 1 runs research-feature

Claude Code session name: pipeline-research-feature (subagent of the pipeline-3557 session)
Claude Code session ID: 8010802d-af68-4fa6-af5a-bc60da14fb82

Why: a pipeline run on sensible#3557 wrote its example around an invented scenario, because pipeline-for-pr step 1 never ran research-feature (added in #857, after the pipeline in #843).

- [x] Step 1 of `pipeline-for-pr/SKILL.md` follows research-feature in full, then update-docs-from-pr step 2; steps 2 and 4 use the use case it finds
- [x] `checklist-template.md` step 1 records customer need, use case, UI changes, and empty sources
- [x] `step_evidence.py`: new `tool` check kind (tool name, optional input pattern, minimum distinct calls); a step can list several skill files, and its window opens at the first one read
- [x] `evidence.yaml` step 1: both skill reads, app repo UI search, Notion and Slack searches (2 each), engine repo issue or PR search
- [x] Tests in `scripts/pipeline/test/` pass
- [x] Checker run on real transcripts parses MCP calls
- [x] Design and implementation docs describe the `tool` kind

Second round, from the sensible#3557 run's findings, approved by Frances:

- [x] A step's evidence window closes where the next started step's window opens, for transcript events and commits; later steps than the current one don't close it
- [x] Partial Reads that together cover every line of a file count as a full read
- [x] Steps 4 and 5 check the full style pass: every `.claude/style-guide/*.md`, editorial preferences, and revise-doc-style
- [x] Step 4 says the example runs on `SENSIBLE_API_KEY`, as step 2 does, and why
- [x] research-feature finds related open and recently merged engine PRs; step 1 checks for it and records them
- [x] Step 4 adds to step 3's comments and never replaces them; create-docs-example says the same for a commented config
- [x] Unattended runs: `Run mode:` header, what changes and what doesn't; the Stop hook asks for every step ticked since the last block shown, and a step that hasn't started gets a one-line status
- [x] The pipeline names other skills' steps by heading; a test checks each named heading exists
- [x] New "Grade the draft" step 6 runs grade-draft (from #882); later steps renumbered; Claude's blind grades stay out of the evidence block
- [x] New `update-pipeline` skill, with two routing requests; `skill_overlap.py` and `skill_checks.py` show no problems
- [x] Tests in `scripts/pipeline/test/` and `scripts/style/test/` pass; checker run on the sensible#3557 transcript
- [x] Explicit handoffs: each step has Reads and Writes lines; step 1 writes the research into the user brief; the checklist links each step's files; file, read, and cites checks prove each handoff
- [ ] Frances reviews the PR

Open items, recorded for later and not built yet (approved by Frances):

- [ ] Let any pipeline step, and any resource a step uses, be skipped on purpose as a control, and recorded in the checklist as a deliberate skip. Resources include the drafting step's style checks (the full style pass, Vale, the Jev judge), json5-commenter, and research-feature's Notion and Slack searches. Then Frances can test whether a step or resource helps or hurts the final docs.
- [ ] Run the same pipeline on the same engine PR with two subagents in parallel, each skipping a different set of steps or resources, each on its own branch, so Frances can compare their outputs.
- [ ] A comparison rubric and report for those paired runs. Offer it to Frances to grade. Claude grades blind first, saving its grades and its guess of hers before she sees the questions, as grade-draft in sensible-docs#882 does. Save both to the private repo fscelliott/sensible-docs-private.
- [x] Built in the gemini-review PR, stacked on this one: Gemini, not Claude, grades drafts on the rubric (`evals/rubric_eval_1st_draft.md`), as an outside judge of Claude's writing. If Gemini's grades fall below the rubric's pass threshold, the draft goes back to Claude with Gemini's specific feedback and suggested fixes for each failing question. Claude revises, and Gemini grades again. Frances's blind grades stay the control. Gemini's context, decided 2026-12-09: a seed pack that a fixed script assembles (the rubric, the changed pages in full and as a diff, the engine PR's body and diff, and `llms.txt`), plus read-only function-calling tools the script runs for it (read a repo file, grep the docs, view a PR in sensible-docs or the engine repo) so it can gather more on its own. The brief isn't in the seed pack: Gemini reads it through a tool if it wants it, and is asked to say where it disagrees with it. Its reply names any question it couldn't judge and what it was missing. Call Gemini with `scripts/ask-gemini.sh "<prompt>"` (built), which wraps Frances's working Vertex AI curl and gets a fresh token from `gcloud auth application-default print-access-token` on each call, so no API key and no new dependency. The Google Cloud project and region go in `.claude/settings.json` `env`. A key or service account is needed only if this runs in CI or a cloud agent.

Gemini review, built in the gemini-review PR (stacked on sensible-docs#881), as Frances approved on 2026-12-09:

- [x] `scripts/gemini_review/review.py`: one round per run; a fixed seed pack; read-only tools with path sandboxing, a repo allowlist for PRs, a cap of 30 calls, and a log; a tool phase and a graded phase with a response schema, validated, retried once, and failing loudly; the record under the `gemini` key in the private repo; a feedback file with an id on every item and no grades
- [x] `review.py` refuses a round before Claude's and Frances's grades are saved, past round 3, after a pass, and without a full response and a docs commit since the last round
- [x] `gemini-review` skill, with two routing requests
- [x] New "Gemini review" step 7 in pipeline-for-pr, after "Grade the draft"; later steps renumbered; checklist fields; `bash`, `file`, `read`, and new `review_rounds` checks
- [x] Gate: steps 8 to 10 have a `gate` check on step 7, and the Stop hook blocks while a step that has begun has a failing gate
- [x] `bash` checks match only the command that runs, not heredoc bodies, multi-line strings, messages, or grep and echo arguments; tested with the sensible#3557 README heredoc and checked against every past transcript
- [x] Tests in `scripts/gemini_review/test/` and `scripts/pipeline/test/`; live round on sensible-docs#858 with a scratch store
- [x] Design: `design/gemini-review/design.md`, and the step evidence design and implementation docs
- [ ] Frances reviews the PR

Grading order, reordered on 2026-12-09 so Gemini and Claude loop on their own and Frances grades last (with sensible-docs#882):

- [x] Pipeline: step 6 Claude grades the draft blind (iteration 0); step 7 Gemini review, with Claude's grade of each revision before the next round, never stopping for Frances; step 8 Frances grades the final draft, always stopping for her; later steps renumbered to 9 to 12
- [x] `review.py`: round 1 needs Claude's iteration 0, round k needs iteration k - 1 of the reviewed commit or one after round k - 1's, no round after Frances's grades, no saved round replaced, and no revision after round 3
- [x] Evidence: `regrades` check, `review_rounds` without a decision field and without pass or fail in its detail, step 8 checks, gates on steps 7 and 8; Stop hook message
- [x] Shared record schema in both design docs; a fixture written by #882's `draft_grade.py`, and a test that compares them once both are in one branch
- [x] End-to-end dry run of the loop with Gemini faked, in a scratch store
- [ ] Frances reviews the reordering
