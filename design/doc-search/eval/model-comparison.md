# Model comparison

Run 2026-11-30 and 2026-12-01 on this machine (AMD Ryzen 5 Pro 7535U, 6 cores, 7 GB of memory under WSL2).

Rows for `bge-small` and `all-MiniLM-L6-v2` are from the final code, which fuses rankings at the section level,
as the tool does. Rows for the other two models are from the first version of the evals, which fused at the
page level. For the two models run both ways, the semantic rows matched, but the fused rows differed by up to
3 first-place hits and 0.04 recall, so read the other two models' fused rows as rough.

## Question bank (30 questions)

| Model | Semantic: first / top 5 / MRR | Fused: first / top 5 / MRR | First build |
|---|---|---|---|
| BAAI/bge-small-en-v1.5 (chosen) | 15 / 25 / 0.65 | 14 / 25 / 0.62 | about 5 min |
| sentence-transformers/all-MiniLM-L6-v2 | 19 / 25 / 0.73 | 14 / 26 / 0.64 | about 1 min |
| BAAI/bge-base-en-v1.5 | 17 / 26 / 0.69 | 15 / 26 / 0.64 | about 15 min |
| snowflake/snowflake-arctic-embed-s | 11 / 19 / 0.51 | 14 / 26 / 0.60 | about 6 min |

Keyword ranking alone, which doesn't depend on the model: 13 / 23 / 0.57.

## PR history (19 docs PRs, 44 edited pages), share of edited pages in the top 5 / 10 / 20

| Model | Semantic | Fused |
|---|---|---|
| BAAI/bge-small-en-v1.5 (chosen) | 0.55 / 0.80 / 0.83 | 0.71 / 0.79 / 0.83 |
| sentence-transformers/all-MiniLM-L6-v2 | 0.62 / 0.74 / 0.79 | 0.64 / 0.76 / 0.83 |
| BAAI/bge-base-en-v1.5 | 0.63 / 0.75 / 0.83 | 0.67 / 0.79 / 0.84 |
| snowflake/snowflake-arctic-embed-s | 0.59 / 0.70 / 0.74 | 0.68 / 0.71 / 0.85 |

Keyword ranking alone: 0.71 / 0.74 / 0.86.

The first PR-history run of `bge-base` was killed for lack of memory while other evals ran alongside it.
Run alone, it peaked at 2.7 GB.
