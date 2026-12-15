# Checklist: API reference links use ref:, not reference:

Claude Code session name: changelog-nov
Claude Code session ID: 5ccce082-c71e-4f82-a5bd-350a2ed20c7f

- [x] Confirm the cause: ReadMe renders `reference:slug` as a literal href, and `ref:slug` as `/reference-link/<slug>`, which resolves
- [x] Fix the December 2026 changelog's three API links live
- [x] Changelog style guide, structural check, final steps, and `check_links.py` say `ref:`
- [x] Vale: `Sensible.RefLinks` blocks `](reference:`; `DocLinks` and `NoDraftLinks` move to `ref:`; fixture and registry updated
- [x] Fix the three docs pages that used `reference:`
- [ ] Open the PR as the docs bot
