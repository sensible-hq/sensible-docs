# Decisions: doc search

Claude made these calls while running unattended on 2026-11-30 and 2026-12-01. Each says what was chosen, why, and what the alternative would have given. Frances hasn't reviewed them yet.

## Scope and setup

**Branch and worktree named `search-index`, not `semantic-search`.** The session was renamed `search-index` before work started, and one name for the session, branch, and checklist folder is easier to find. Nothing depends on the name.

**Design files go in `design/doc-search/`, and the checklist and progress log in `.claude/sessions/search-index/`.** `design/<topic>/design.md` and `implementation.md` are the existing convention, as in `design/pipeline-step-evidence/`. The project rules put session checklists under `.claude/sessions/`.

**The work started at 4:59pm on Nov 30, not 3:45pm.** The 3:45 start was scheduled only in memory, and the session restarted, which lost it. The Dec 1 resume was saved to disk instead.

## The tool

**A command-line script, not an MCP server or a hook.** Agreed in conversation before the work began: nothing to keep running, and it fits the rule of keeping integrations small.

**Embeddings run locally with fastembed.** No API key, no per-query cost, and no docs text sent to a third party. The alternative, a hosted embedding API, would build faster but needs a key and network access on every query.

**A private virtual environment in `~/.cache/doc-search/venv`.** The system Python lacks `ensurepip`, so the environment is created with `--without-pip` and filled by the system pip. This keeps fastembed and onnxruntime out of the global Python that other repo scripts use. The cost is one setup of about a minute, shared by every worktree.

**Licenses checked before committing.** All 29 installed packages are MIT, BSD, Apache-2.0, PSF, or MPL-2.0. `certifi` and `tqdm` are MPL-2.0, a file-level copyleft that only matters if the files are modified, which they aren't. The model is MIT.

**The index includes the OpenAPI specs.** The `reference/**/*.md` files are mostly stubs that point at an operation, and the content lives in `reference/*.json`. Each operation and each schema with described properties becomes a section. Without them, API questions would find only stub titles.

**Hidden pages are indexed but excluded from results by default.** Draft pages outranked their published versions, as `draft-file-types.md` did for "what file types can I upload." Excluding them raised the mean reciprocal rank from 0.61 to 0.65 on the question bank. `--hidden` brings them back, because a draft can matter when researching a change.

**Index storage is JSON plus a raw float32 file, not a vector database.** About 1,500 sections at 384 numbers each is 2.3 MB, and a full scan takes milliseconds. A vector database would add a dependency for no measurable gain at this size.

**The splitting code depends only on the standard library and PyYAML.** That lets its tests run in the existing `Test scripts` workflow, which installs only `pyyaml` and `pytest`.

## Ranking

**Fused ranking is the default, and keyword ranking is computed at query time.** On the PR-history eval, the fused ranking holds 71% of edited pages in the top 5, against 55% for meaning alone. The keyword ranking is BM25 over the stored section text, recomputed on every query; a keyword-only search takes 0.2 seconds end to end. That reverses the earlier conversation's call to drop a keyword index, on evidence, but keeps its reason: there is still no second index to maintain.

**Keyword ranking alone was not made the default, although it ties fused at the top 5 and beats it at the top 20.** Fused holds more edited pages in the top 10, 79% against 74%. It also does better on plain-language questions, with a mean reciprocal rank of 0.62 against 0.57. A researcher reads about the top 10, so the top 10 decided it.

**`--mode semantic` stays available, and the skill uses it for the user-phrased query.** Meaning alone ranked the right page first on the most bank questions (15 of 30 for `bge-small`). Fusion costs a little there, because the keywords in a plain question are common words.

**The model is `BAAI/bge-small-en-v1.5`.** It scored the best fused results on PR history, the eval with real labels and the closest match to pipeline research. `all-MiniLM-L6-v2` did better on the question bank, with 19 of 30 first against 15, and builds in about a minute instead of 5. It scored 0.64 against 0.71 at the top 5 on PR history, though, and it reads only the first 256 tokens of a section, while most sections are longer. The 5-minute build happens once per machine. `bge-base` was no better and takes 15 minutes. `snowflake-arctic-embed-s` was the weakest.

## Evals

**Two evals rather than the mcp-search-eval process alone.** The bank's questions are page-level and match `llms.txt` descriptions, so an agent using grep and the page index answered all 18 tested questions. Pipeline research asks a different question: which pages does this engine change touch. So a second eval was built from 19 merged docs PRs that cite an engine PR, with the pages each one edited as the answer key.

**PR-history cases search the docs as they were before each docs PR.** Today's docs contain the words each docs PR added, which would make the eval look better than real research. The parent of each squash-merge commit is the "before" state, because `gh` doesn't expose a base commit for merged PRs. Pages a docs PR created are excluded from its answer key, because no search could find a page that didn't exist yet.

**Bank labels were written by Claude and not reviewed.** No human labels existed. They're in `scripts/doc_search/eval/questions.yaml` for Frances to correct. The PR-history labels need no review, because they come from merged PRs.

## Pipeline changes

**The method lives in `update-docs-from-pr` step 2, not in `pipeline-for-pr`.** `pipeline-for-pr` step 1 already follows that step, and `update-docs-from-pr` also runs on its own. `update-existing-doc` points to the same step rather than repeating it.

**`pipeline-for-pr` step 1's evidence check now requires reading `llms.txt` and at least one doc search.** Without it, an agent under pressure falls back to grep, which is the weakness this work set out to fix. The cost is that a step 1 report can't pass without both. The matching test in `scripts/pipeline/test/` was updated.

**The two research commands were added to `allowed-tools` in both skills.** Without that, an unattended run would stop at a permission prompt.

**The skill tells Claude to read the top 10, not the top 5.** The PR-history eval found about 1 in 12 edited pages at ranks 6 to 10.

## Publishing

**The branch is pushed, and no PR is opened.** Frances asked for that. Opening a PR is hers to do after she reads these files.
