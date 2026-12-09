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
- [ ] Frances reviews the PR
