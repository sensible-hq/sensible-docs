# Checklist: final proofread and link check for the changelog skill

Claude Code session name: changelog-nov
Claude Code session ID: 5ccce082-c71e-4f82-a5bd-350a2ed20c7f

- [x] `final-steps.md`: pull the live page, Vale, link check, proofread, guarded push
- [x] Scripts: `pull_changelog.py`, `push_changelog.py` (refuses if the page changed since the pull), `check_links.py`
- [x] Skill: Step 7 points at the final steps; Step 6 tells Frances to navigate away and back after an API update
- [x] Checklist template and `evidence.yaml`: new step 6, cursor update moves to step 7
- [x] Tests: 132 pass in `scripts/pipeline/test/`
- [x] Tried on the December 2026 page: pull, link check (17 ok, 4 hidden pages noted), push refused on a stale base
- [ ] Open the PR as the docs bot
