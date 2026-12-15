# Checklist: step evidence for the changelog skill

Claude Code session name: changelog-nov
Claude Code session ID: 5ccce082-c71e-4f82-a5bd-350a2ed20c7f

- [x] Generalize `scripts/pipeline/step_evidence.py` and the Stop hook to read a changelog checklist
- [x] Add `.claude/skills/changelog/checklist-template.md` and `evidence.yaml`
- [x] Add `lacks` and `every` to the `file` check
- [x] Tests: `scripts/pipeline/test/test_changelog_evidence.py`, and the existing suite still passes
- [x] Run the checks on the December 2026 session's transcript
- [x] Point the changelog skill and the fetch subskill at the checklist; save the PRs body to `drafts/`
- [x] Visible inline dispositions in the fetch subskill
- [x] Cursor: November 2026 changelog recorded, fetched through 2026-12-08
- [ ] Open the PR as the docs bot
