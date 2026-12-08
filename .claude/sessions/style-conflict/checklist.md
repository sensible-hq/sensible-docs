# Split rule-observability (#832) into reviewable PRs

Claude Code session name: style-conflict
Claude Code session ID: 8f0fc0e4-06fe-45c6-845f-18e5f94036cc

Plan (Frances chose this over merging #832 whole): three PRs off v0, then close #832.
Drop rule_hygiene.py relations and crossfire; v0's check_overlap.py already does both.

- [x] PR 1, rule-scope (merged as #861): scope and applies_to on every rule, 22 prose rules registered, rule_map.py and HIERARCHY.md
  - [x] Cherry-picked 9d946d7f9; kept v0's applies field and gave the 22 new rules applies lists
  - [x] check_registry.py: 64 rules, 0 problems; pytest scripts/style/test: 41 passed
  - [x] Settled 10 of the 11 new pairs (overlaps.yaml; feature-name-caps overrides word-list)
  - [x] feature-name-caps vs terminology: lowercase "sections" wins; rule and guide no longer capitalize it
  - [x] Open PR: #861
- [x] PR 2, skill-checks (merged as #862): skill checks, stacked on rule-scope; skill_checks.py 0 problems on two runs
- [x] PR 3, new-rule-gate (merged as #863): gate rebuilt on check_overlap.py, stacked on skill-checks; live run blocks 4 of #861's rules on borderline Jev pairs
- [x] Close #832, linking the three PRs
- [ ] PR 4, rule-weekly: the rest of #832 except usage scores
  - [x] Vale hook: an alert is listed once per session, with a one-line count of kept alerts on every edit
  - [x] Google.WordListCase stops flagging a capitalized Email
  - [x] Judge gates on the probability of the violation choices; all specs recalibrated (sensible-gerunds now trusted)
  - [x] Weekly cleanup (style-weekly.yml) with check_overlap.py in place of relations and cross-fire; rule_overlap.yml folded in
  - [x] rule_hygiene.py trimmed to the choice catalog and choice overlap; opening-sentence's mechanism choice renamed returns-value
  - [x] Open PR: #865
- Left out: usage scores (rule_usage.py); remove the rule-observability worktree once PR 4 merges
