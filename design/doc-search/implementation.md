# Implementation: semantic search over the docs

The design is in `design.md`. This file says where each part lives and how to change it.

## Files

| File | What it does |
|---|---|
| `scripts/doc_search/search.sh` | Entry point. Creates the private virtual environment in `~/.cache/doc-search/venv` on first use, recreates it when `requirements.txt` changes, then runs `search.py`. |
| `scripts/doc_search/search.py` | The command line: refreshes the index, embeds the query unless the mode is `keyword`, and prints ranked sections. Loads fastembed. |
| `scripts/doc_search/docindex.py` | Splitting pages into sections, the manifest and freshness check, the shared embedding cache, and the three ranking modes, including BM25 at query time. Standard library plus PyYAML, so its tests run in CI without the embedding stack. |
| `scripts/doc_search/requirements.txt` | Pinned dependencies, with the license check recorded. |
| `scripts/doc_search/test/test_docindex.py` | Unit tests with a fake embedder. Runs in the `Test scripts` workflow. |
| `scripts/doc_search/eval/questions.yaml` | The 30 mcp-search-eval questions, each with the pages expected to answer it. |
| `scripts/doc_search/eval/run_eval.py` | Scores the question bank in each of the tool's three modes. |
| `scripts/doc_search/eval/pr_cases.json` | 19 merged docs PRs: the engine PR's text, the pages the docs PR edited, and the commit before it. |
| `scripts/doc_search/eval/run_pr_eval.py` | Scores PR history in each mode, searching the docs as they were at each case's commit. |
| `design/doc-search/eval/` | Eval reports, the model comparison, and the agent comparison. |

## Usage

```
scripts/doc_search/search.sh "Let the OCR preprocessor run when an anchor is missing"
scripts/doc_search/search.sh --mode semantic "how do I know if my extraction is accurate"
scripts/doc_search/search.sh --mode keyword --pages "angleFilter removeLines"
scripts/doc_search/search.sh --pages -k 5 "split one PDF into several documents"
scripts/doc_search/search.sh --hidden "draft page about LLM models"
scripts/doc_search/search.sh --json "tiebreaker on currency fields"
```

| Option | Effect |
|---|---|
| `--mode M` | `fused` (default), `semantic`, or `keyword`. `keyword` skips the model and returns only sections that contain a query word. |
| `-k N` | Number of results, default 8. |
| `--per-page N` | Most sections from any one file, default 2. |
| `--pages` | One line per file instead of sections with snippets. |
| `--hidden` | Include pages with `hidden: true`. |
| `--json` | Results as JSON, for scripts. |
| `--root PATH` | Search another checkout instead of this script's worktree. |
| `--model NAME` | Another fastembed model. Each model keeps its own index. |

Results print in rank order without scores, because fused scores mean nothing outside one result list; `--json` includes them. A line on stderr reports any refresh: files changed or removed, sections embedded, and the time it took. No line means nothing changed.

## Storage

| Path | Contents | Shared by |
|---|---|---|
| `<worktree>/.cache/doc-search/<model>/index.json` | Model, chunker version, manifest of file hashes, and every section's path, anchor, heading, and text | One worktree |
| `<worktree>/.cache/doc-search/<model>/vectors.f32` | One float32 vector per section, in the same order | One worktree |
| `~/.cache/doc-search/embeddings.sqlite` | Vectors keyed by model and a SHA-256 hash of section text | Every worktree |
| `~/.cache/doc-search/models/` | The downloaded model | Every worktree |
| `~/.cache/doc-search/venv/` | The Python environment | Every worktree |

`.cache/` is already in `.gitignore`. Both index files are written to temporary names and then renamed, so a search running at the same time never reads half an index. To start over, delete `~/.cache/doc-search` and the worktree's `.cache/doc-search`.

## Sections

`chunk_markdown` reads the front matter, then splits the body at `#` to `####` headings outside code fences. A section's heading is its trail, such as `Multicolumn > Examples > Notes`, and its anchor is the slug of its last heading. A section under 40 characters merges into the next one. A section over 1,500 characters, about 400 tokens, splits at paragraph breaks. Images, HTML tags, and link targets are removed; link text and code blocks are kept.

`chunk_openapi` makes one section per operation, from its summary, description, and described parameters, and one per schema with described properties.

## Changing things

- **How pages are split:** edit `chunk_markdown` or `chunk_openapi`, then bump `CHUNKER_VERSION` in `docindex.py`. Without the bump, unchanged files keep their old sections.
- **The model:** change `MODEL` in `search.py`. The new model builds its own index and cache entries; the first build takes minutes.
- **Dependencies:** edit `requirements.txt`, check the license of every new package, and record it in the file's comment. The next search recreates the environment.
- **Front matter fields:** when pages get ontology fields, add them to the page summary section in `chunk_markdown` and bump `CHUNKER_VERSION`.

## Testing

```
cd scripts/doc_search/test && python3 -m pytest -q
~/.cache/doc-search/venv/bin/python scripts/doc_search/eval/run_eval.py
~/.cache/doc-search/venv/bin/python scripts/doc_search/eval/run_pr_eval.py
```

Both evals take `--model` and `--out`. A new model's first run builds its index, which can take 15 minutes for a base-size model, and peaks near 2.7 GB of memory. Run one eval at a time.

The 17 unit tests cover splitting, hidden pages, OpenAPI sections, every refresh path, and the ranking modes. The refresh paths are first build, no change, an edited page, a deleted page, a new worktree that reuses the cache, a front-matter edit that changes no section, and a chunker change. Four deliberate bugs each made a test fail: two in the refresh logic, one that dropped the keyword ranking from fusion, and one that left keyword results unsorted.
