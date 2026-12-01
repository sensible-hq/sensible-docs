#!/usr/bin/env python3
"""Score page retrieval for the questions in questions.yaml: the tool's three modes: semantic, keyword (BM25),
and fused, the default. Run it with the doc-search environment:

    ~/.cache/doc-search/venv/bin/python scripts/doc_search/eval/run_eval.py [--model NAME] [--out FILE]

Prints hit@1, hit@3, hit@5, hit@10 and mean reciprocal rank per ranking, then one row per question.
A question is a hit at k when any expected page is among the top k pages.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import search  # noqa: E402
from docindex import EmbeddingCache, Index  # noqa: E402

MODES = ("semantic", "keyword", "fused")


def page_ranking(index, qv, text: str, mode: str, hidden: bool = False) -> list[str]:
    """Pages in the order the tool would show them, one entry per page."""
    return [c.path for _, c in index.search(qv, k=60, per_file=1, include_hidden=hidden, query_text=text, mode=mode)]


def rank_of(ranking: list[str], expected: set[str]) -> int | None:
    for i, p in enumerate(ranking, 1):
        if p in expected:
            return i
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=search.MODEL)
    ap.add_argument("--hidden", action="store_true", help="include hidden pages, as search.py --hidden does")
    ap.add_argument("--out", type=Path, help="also write the report to this file")
    args = ap.parse_args()

    root = search.worktree_root()
    qs = yaml.safe_load((HERE / "questions.yaml").read_text())["questions"]
    model = search.load_model(args.model)
    index = Index(root / ".cache/doc-search" / args.model.replace("/", "__"), args.model)
    index.refresh(root, lambda t: [v.tolist() for v in model.passage_embed(t, batch_size=32)],
                  EmbeddingCache(search.HOME_CACHE / "embeddings.sqlite"))

    arms = {m: [] for m in MODES}
    rows = []
    for q in qs:
        expected = {f"docs/{p}" for p in q["expect"]}
        qv = next(iter(model.query_embed([q["q"]]))).tolist()
        rankings = {m: page_ranking(index, qv, q["q"], m, args.hidden) for m in MODES}
        ranks = {m: rank_of(r, expected) for m, r in rankings.items()}
        sem = rankings["semantic"]
        for arm, r in ranks.items():
            arms[arm].append(r)
        rows.append((q["id"], ranks, sem[0].removeprefix("docs/")))

    lines = [f"Model: {args.model}; {len(qs)} questions; {len(index.chunks)} sections indexed", "",
             "| Ranking | hit@1 | hit@3 | hit@5 | hit@10 | MRR |", "|---|---|---|---|---|---|"]
    for arm, ranks in arms.items():
        hit = lambda k: sum(1 for r in ranks if r and r <= k)  # noqa: E731
        mrr = sum(1 / r for r in ranks if r) / len(ranks)
        lines.append(f"| {arm} | {hit(1)} | {hit(3)} | {hit(5)} | {hit(10)} | {mrr:.2f} |")
    lines += ["", "| Question | semantic | keyword | fused | semantic top page |", "|---|---|---|---|---|"]
    for qid, ranks, top in rows:
        cell = lambda r: str(r) if r else "-"  # noqa: E731
        lines.append(f"| {qid} | {cell(ranks['semantic'])} | {cell(ranks['keyword'])} | "
                     f"{cell(ranks['fused'])} | {top} |")
    report = "\n".join(lines)
    print(report)
    if args.out:
        args.out.write_text(report + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
