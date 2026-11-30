# Opening fragment rule

Claude Code session name: opening-fragment-rule (no custom name set)
Claude Code session ID: 8f0fc0e4-06fe-45c6-845f-18e5f94036cc
Branch: opening-fragment-rule (worktree: ~/GitHub/sensible-docs-opening-fragment-rule)

Trigger: the weekly Style rule overlap run 46434880487 failed on two pairs Jev scored at the 0.70 cutoff.

- [x] Reword sensible-opening-sentence: a reference page opens with a sentence fragment whose implied
      subject is the feature; any other opening is an exception Frances decides
- [x] sensible-opening-sentence overrides sensible-explicit-actor; explicit-actor's statement excludes
      the opening fragment
- [x] Judgment spec: full-sentence openings go to review; recalibrated (8 cases, precision and recall 1.0)
      and re-recorded the Jev test fixtures
- [x] Guides: revise-doc-style SKILL.md and style-guide-overview.md say the same
- [x] Settle sensible-internal-terms / sensible-terminology as distinct; rehash
      sensible-explicit-actor / sensible-terminology
- [x] sensible-opening-sentence also overrides sensible-scenario-first, which the rewording surfaced (Jev 0.70)
- [x] Open PR: #856
- [x] Reverted the areas field: #832's scope field was there first
- [ ] Frances merges #847 (cache save, opening-sentence overrides explicit-actor); then merge v0 into this branch
- [ ] #832: resolve conflicts with v0; make check_overlap.py skip page-type rules whose applies_to differ
