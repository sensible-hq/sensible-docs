# Checklist: review first, style after

Claude Code session name: review-first
Claude Code session ID: 8010802d-af68-4fa6-af5a-bc60da14fb82

Stacked on sensible-docs#886 (experiment-runs).

- [x] Reorder pipeline-for-pr: content-only drafting, Gemini review, then a style pass step with Claude's final grade
- [x] Move the style checks in evidence.yaml to step 8, gate steps 9 to 12 on it, and update the template, tests, and hook
- [x] Update experiment-run, gemini-review, grade-draft, frances.md, update-pipeline, update-docs-from-pr, design docs
- [x] Gemini gives problems, not prose: `goal` replaces `fix`, no house-style judging, verbatim quotes
- [x] Nudge Gemini once to read the brief; record its investigation
- [x] Record tokens per round from usageMetadata
- [x] Hard cap of 3 rounds, with a test
- [x] Merge experiment-runs after its rework: the run comes from the worktree's marker, so no skill here passes `--run`; the style pass step's grade has a `run_marker` check; routing recordings regenerated for this branch's descriptions
- [ ] Live check on sensible-docs#858: blocked, the gcloud application-default login needs an interactive reauth
