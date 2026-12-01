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
- [x] PR 3, new-rule-gate: gate rebuilt on check_overlap.py, stacked on skill-checks; live run blocks 4 of #861's rules on borderline Jev pairs
- [ ] Close #832, linking the three PRs
- Later, only if Frances wants it: usage scores (rule_usage.py)
