# Doc search for research

Claude Code session name: search-index
Claude Code session ID: 6c5e03b0-4028-48c5-9a7f-10916a05d996
Branch: search-index (worktree: ~/GitHub/sensible-docs-search-index)

Goal: give the pipeline's research step a search that finds pages using different words than the PR, and
point Claude at the published page index, https://docs.sensible.so/llms.txt.

- [x] Worktree and branch; worktree path added to additionalDirectories in the main checkout
- [x] License check: every package MIT, BSD, Apache-2.0, PSF, or MPL-2.0; model MIT
- [x] Search script: sections split at headings, OpenAPI operations and schemas, hidden pages behind --hidden
- [x] Self-refreshing index per worktree, with a shared embedding cache across worktrees
- [x] Ranking modes: fused (default), semantic, keyword
- [x] Unit tests (17), each refresh and ranking path; four deliberate bugs each caught; added to the Test scripts workflow
- [x] Question-bank eval, 30 questions, four models
- [x] PR-history eval, 19 merged docs PRs, docs searched as they were before each PR
- [x] Agent comparison: grep and llms.txt, with and without doc search
- [x] Model chosen: bge-small-en-v1.5
- [x] update-docs-from-pr step 2: page index, grep, doc search; update-existing-doc points to it
- [x] pipeline-for-pr step 1: evidence check requires llms.txt and a doc search; its test updated
- [x] design.md, implementation.md, decision.md, eval reports
- [x] Test suites pass: doc_search 17, pipeline 26, style 38; registry check clean
- [x] Branch pushed; no PR opened
- [ ] Frances reviews decision.md and the bank labels in scripts/doc_search/eval/questions.yaml
- [ ] Frances opens the PR, or asks for changes
