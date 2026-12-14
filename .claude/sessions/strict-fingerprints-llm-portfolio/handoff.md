# Handoff: pipeline for sensible#3215

Start here. The previous session (`fallback_fingerprints`, ID 9726de4a-cd0c-4a7b-8c59-b42c95c0d673) found that sensible#3215 isn't documented, and that `fingerprint-mode.md` contradicts it. It did the preliminary research in `research.md` beside this file. Nothing is drafted yet.

## To start

1. Run the `pipeline-for-pr` skill with `3215` and these hints: "related: sensible#2812 (fingerprints in LLM portfolios), sensible#3523 and #3524 (fallback type and portfolio errors, already documented in sensible-docs#857 and #867); see .claude/sessions/strict-fingerprints-llm-portfolio/research.md".
2. Fill in `checklist.md`'s header with this session's name and ID. Write `.claude-session` to the worktree root as `<session-name> .claude/sessions/strict-fingerprints-llm-portfolio/checklist.md <session-uuid> /home/franc/GitHub/sensible-docs-strict-fingerprints-llm-portfolio`.
3. Step 1 (research) can build on `research.md`. It still has to read `update-docs-from-pr` and run the two `gh` commands literally, with the PR number, not a shell variable: `step_evidence.py` matches the command text.

## Already set up

- Worktree: `/home/franc/GitHub/sensible-docs-strict-fingerprints-llm-portfolio`, branch `strict-fingerprints-llm-portfolio`, off v0 at 5ad798827, listed in `.claude/settings.json` `additionalDirectories`. Not pushed.
- This worktree is the docs branch for the whole run. Step 4 can reuse it rather than creating another.

## Gotchas from the last run

- `gh pr edit` fails in these repos with a GraphQL "Projects (classic)" error. Edit PR bodies with `gh api -X PATCH repos/sensible-hq/sensible-docs/pulls/<n> -F body=@file`.
- `.claude-session` conflicts on every merge of v0, because other branches commit theirs. Keep this branch's line.
- The doc-test unit suite needs `scripts/doc-detective/requirements.txt` installed. This machine can't make a venv, so use `python3 -m pip install --target <scratch> --require-hashes -r scripts/doc-detective/requirements.txt` and run with `PYTHONPATH=<scratch>`.
- The style hook blocks links to `doc:draft-*` slugs.
- An example PDF linked from v0 404s until the PR merges, so code tests on a new example document can run only on a scratch copy pointing at the branch, until merge. After merge, the push CI run tests it (see `close-docs-pr` step 3).
- Fixture doc types need `"schema": {"ocr_engine": "amazon"}`, which Sensible sets on create, or the runner reports drift.
- Portfolio code tests can mix fixtures with the page's own configs and name a `fallback_type` (added in sensible-docs#857). The runner doesn't yet send `segment_documents_with: "llm"`: `markup._segmentation` accepts only `"fingerprints"`. Testing LLM-mode claims as code tests needs that extension, or record-only claims.
- Test-account doc types with LLM descriptions: `llm_auto_insurance_quotes`, `llm_loss_run_reports`, `w9_forms`, `other_documents`. Personal account: `auto_insurance_quotes`/`anyco`, `loss_run_reports`/`acme`, `other_documents`/`catch_all`.
- Frances's review preferences from the last run: scenario-first wording, one source of truth per fact (portfolio.md for portfolio behavior; other pages link to its section, not out to concept pages), no repeated advice, no self-explanatory 400s in docs, Title Case parameter names in prose (not code-formatted), `$ref` instead of duplicated schema descriptions, and reply to every GitHub review comment when fixing it.
