# Design: semantic search over the docs for research

## Problem

The research step of `pipeline-for-pr` finds affected pages with grep. Grep finds a page only when the page uses the words Claude searched for. Research fails when the docs use different words than the PR or the user would: a PR says "split a PDF into documents," and the page says "portfolio." Front matter with ontology terms would narrow that gap, but the pages don't have it yet.

## Decision

Research uses three tools, in this order:

1. **The published page index**, `https://docs.sensible.so/llms.txt`, read in full. It lists every published page with a one-line description, so Claude knows which pages exist before it searches for words.
2. **Grep**, for exact names from the PR: parameters, methods, error messages.
3. **Doc search**, a local command-line script that ranks sections by meaning and by keywords together, then merges the two rankings. Meaning finds sections that share no words with the query. Keywords keep exact parameter names at the top, which matters because engine PRs name their parameters.

Grep stays the tool for an exhaustive list of exact matches. Doc search is for "which pages does this change touch," where grep needs the right word first. The decisions behind each choice, with the evidence, are in `decision.md`.

## How doc search works

```
scripts/doc_search/search.sh "Let the OCR preprocessor run when an anchor is missing"
```

- **What it indexes:** `docs/**/*.md`, `reference/**/*.md`, and each operation and described schema in `reference/*.json`. Pages are split at headings outside code fences, so a result is a section, `path#anchor`, not a whole page. Each page with a description also gets a summary section built from its front matter. Hidden pages are indexed but left out of results unless `--hidden` is given.
- **Ranking:** three modes. `fused`, the default, merges the meaning ranking and the keyword ranking by reciprocal rank. `semantic` uses meaning alone, which works best for a question phrased the way a user would ask it. `keyword` uses BM25 alone and doesn't load the model, so it answers in a fraction of a second. Keyword scores are computed at query time from the stored section text, so there's no second index to keep fresh.
- **The model:** `BAAI/bge-small-en-v1.5`, run locally on the CPU through fastembed. No API key, no network after the first model download, no cost per query.
- **Where the index lives:** in the worktree, under the gitignored `.cache/doc-search/`. Each worktree indexes its own branch's docs, so pages a branch adds or changes are searchable on that branch.
- **Freshness:** every query hashes each source file and compares the hash to the manifest stored in the index. Only added or changed files are split again, and deleted files leave the index. Nothing else keeps the index fresh: no hook, no scheduled job. The check covers every source of change, including edits, pulls, rebases, and other sessions.
- **The shared cache:** vectors are cached in `~/.cache/doc-search/embeddings.sqlite`, keyed by model and section text. Identical text always produces the same vector, so a new worktree embeds only the sections its branch changed.
- **Forced rebuilds:** the index stores the model name and a chunker version. A change to either rebuilds the index rather than mixing old and new sections. A rebuild still reuses every cached vector whose section text didn't change.
- **Dependencies:** a private virtual environment in `~/.cache/doc-search/venv`, created by `search.sh` on first use from the pinned `requirements.txt`, and recreated when that file changes. Every package is MIT, BSD, Apache-2.0, PSF, or MPL-2.0. No GPL, AGPL, or SSPL.

## What it costs

| Event | Time |
|---|---|
| First build on a machine (about 1,500 sections) | about 5 minutes |
| First query in a new worktree | under 1 second of indexing, because the cache supplies the vectors |
| A query after editing one page | about 1 second of indexing |
| A query when nothing changed | about 1.6 seconds, mostly loading the model; 0.2 seconds with `--mode keyword` |

## How well it works

Two evals, both in `scripts/doc_search/eval/`. Full reports are in `eval/` next to this file.

**PR history.** 19 merged docs PRs that cite an engine PR. The query is the engine PR's title and the start of its body. The answer key is every existing page the docs PR edited, 44 pages in all, so the labels come from real merged work. Each case searches the docs as they were before the docs PR, so a page can't be found by words the docs PR added.

| Mode | Edited pages in top 5 | Top 10 | Top 20 |
|---|---|---|---|
| fused (default) | 71% | 79% | 83% |
| semantic | 55% | 80% | 83% |
| keyword | 71% | 74% | 86% |

**Question bank.** The 30 mcp-search-eval questions, with expected pages Claude labeled. These are plain-language questions, where meaning matters more than keywords.

| Mode | Right page first | In top 5 | Mean reciprocal rank |
|---|---|---|---|
| semantic | 15 of 30 | 25 | 0.65 |
| fused (default) | 14 of 30 | 25 | 0.62 |
| keyword | 13 of 30 | 23 | 0.57 |

So `pipeline-for-pr` searches once with the PR's text in the default mode, and once with `--mode semantic` phrased as a user would ask.

## Limits

- On PR history, keyword ranking alone matches the default at the top 5 and beats it at the top 20. Meaning adds most between ranks 6 and 10. Doc search is a modest gain, not a breakthrough.
- Neither eval shows that Claude researches better with doc search than with grep and the page index. Two subagents answered 18 bank questions, one with grep and `llms.txt` only, one with doc search too. Both found a right page for all 18. The page index alone answers most page-level questions.
- The index covers the repo's markdown and OpenAPI specs. It doesn't cover the engine repo, PR diffs, or the changelog.
- The published `llms.txt` reflects the live docs. A page new on a branch is found only through grep or doc search.
- The bank's expected pages were labeled by Claude and not reviewed by a person.

## Later

- When pages get ontology front matter, add those fields to the page summary section in `chunk_markdown`, bump `CHUNKER_VERSION`, and rerun both evals.
- The real test is a pipeline run: compare the pages step 1 reports against the pages the docs PR ends up editing. Add each new docs PR to `pr_cases.json`.
