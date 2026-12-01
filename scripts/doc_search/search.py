#!/usr/bin/env python3
"""Semantic search over this worktree's docs: docs/**/*.md, reference/**/*.md, and the OpenAPI specs.

By default it merges two rankings: meaning (embeddings), which finds sections that use different words than
the query, and keywords (BM25), which favors exact names. Use grep for an exhaustive list of exact matches. The index refreshes itself on every run, so there is nothing to
rebuild by hand. Run it through search.sh, which sets up the embedding stack on first use.

    scripts/doc_search/search.sh "split one PDF into several documents"
    scripts/doc_search/search.sh --pages "how accurate is my extraction"
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docindex import EmbeddingCache, Index  # noqa: E402

MODEL = "BAAI/bge-small-en-v1.5"
HOME_CACHE = Path(os.environ.get("DOC_SEARCH_HOME", Path.home() / ".cache/doc-search"))


def worktree_root() -> Path:
    out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         cwd=Path(__file__).resolve().parent)
    return Path(out.stdout.strip()) if out.returncode == 0 else Path(__file__).resolve().parents[2]


def load_model(name: str):
    from fastembed import TextEmbedding
    models = HOME_CACHE / "models"
    try:  # offline after the first download
        return TextEmbedding(name, cache_dir=str(models), local_files_only=True)
    except Exception:
        return TextEmbedding(name, cache_dir=str(models))


def snippet(text: str, width: int = 220) -> str:
    body = text.split("\n\n", 1)[-1]  # drop the heading line the chunk text starts with
    body = " ".join(body.split())
    return body if len(body) <= width else body[:width].rsplit(" ", 1)[0] + " ..."


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", nargs="+", help="what you're looking for, in plain words")
    ap.add_argument("-k", type=int, default=8, help="number of results (default 8)")
    ap.add_argument("--per-page", type=int, default=2, help="most sections from any one file (default 2)")
    ap.add_argument("--pages", action="store_true", help="list matching files only, one line each")
    ap.add_argument("--mode", choices=("fused", "semantic", "keyword"), default="fused",
                    help="fused (default) merges meaning and keyword rankings; semantic or keyword uses one")
    ap.add_argument("--hidden", action="store_true", help="include pages marked hidden: true, such as drafts")
    ap.add_argument("--json", action="store_true", help="print results as JSON")
    ap.add_argument("--root", type=Path, help="docs checkout to search (default: this script's worktree)")
    ap.add_argument("--model", default=MODEL, help=f"fastembed model (default {MODEL})")
    args = ap.parse_args()

    root = (args.root or worktree_root()).resolve()
    query = " ".join(args.query)
    model = None

    def embed(texts: list[str]) -> list[list[float]]:
        nonlocal model
        model = model or load_model(args.model)
        return [v.tolist() for v in model.passage_embed(texts, batch_size=32)]

    t0 = time.time()
    index = Index(root / ".cache/doc-search" / args.model.replace("/", "__"), args.model)
    stats = index.refresh(root, embed, EmbeddingCache(HOME_CACHE / "embeddings.sqlite"))
    if stats.changed or stats.removed:
        print(f"[index] {stats.files} files, {stats.changed} changed, {stats.removed} removed, "
              f"{stats.embedded} sections embedded, {time.time() - t0:.1f}s", file=sys.stderr)

    qv = None
    if args.mode != "keyword":
        model = model or load_model(args.model)
        qv = next(iter(model.query_embed([query]))).tolist()
    results = index.search(qv, k=args.k, per_file=1 if args.pages else args.per_page,
                           include_hidden=args.hidden, query_text=query, mode=args.mode)

    if args.json:
        print(json.dumps([{"score": round(s, 4), "path": c.path, "anchor": c.anchor, "heading": c.heading,
                           "snippet": snippet(c.text)} for s, c in results], indent=2))
        return 0
    for i, (score, c) in enumerate(results, 1):
        loc = f"{c.path}#{c.anchor}" if c.anchor else c.path
        if args.pages:
            print(f"{i}. {c.path}  ({c.heading.split(' > ')[0]})")
            continue
        print(f"{i}. {loc}\n   {c.heading}\n   {snippet(c.text)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
