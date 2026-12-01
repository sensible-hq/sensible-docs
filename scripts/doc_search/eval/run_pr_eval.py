#!/usr/bin/env python3
"""Score how well each ranking finds the pages a real docs PR edited, given only the engine PR's text.

For each case in pr_cases.json, the docs are taken from the case's base commit, before the docs PR changed
them, so a page can't be found by words the docs PR added. Run it with the doc-search environment:

    ~/.cache/doc-search/venv/bin/python scripts/doc_search/eval/run_pr_eval.py [--model NAME] [--out FILE]

Recall@k is the share of a case's edited pages that appear in the top k pages, averaged over cases.
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import search  # noqa: E402
from docindex import EmbeddingCache, Index  # noqa: E402
from run_eval import MODES, page_ranking  # noqa: E402

KS = (5, 10, 20)


def checkout(root: Path, commit: str, dest: Path) -> None:
    tar = subprocess.run(["git", "-C", str(root), "archive", commit, "docs", "reference"],
                         capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(dest, filter="data")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=search.MODEL)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    root = search.worktree_root()
    cases = json.loads((HERE / "pr_cases.json").read_text())["cases"]
    model = search.load_model(args.model)
    cache = EmbeddingCache(search.HOME_CACHE / "embeddings.sqlite")
    embed = lambda t: [v.tolist() for v in model.passage_embed(t, batch_size=32)]  # noqa: E731

    arms = MODES
    recall = {a: {k: [] for k in KS} for a in arms}
    rows = []
    for c in cases:
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp)
            checkout(root, c["base"], snap)
            index = Index(snap / ".cache/doc-search", args.model)
            index.refresh(snap, embed, cache)
            qv = next(iter(model.query_embed([c["q"]]))).tolist()
            rankings = {m: page_ranking(index, qv, c["q"], m) for m in MODES}
        expected = {f"docs/{p}" for p in c["expect"]}
        row = {}
        for arm, ranking in rankings.items():
            for k in KS:
                recall[arm][k].append(len(expected & set(ranking[:k])) / len(expected))
            row[arm] = len(expected & set(ranking[:10]))
        rows.append((c["id"], len(expected), row))
        print(f"{c['id']}: {row}", file=sys.stderr)

    lines = [f"Model: {args.model}; {len(cases)} docs PRs; {sum(r[1] for r in rows)} edited pages", "",
             "| Ranking | " + " | ".join(f"recall@{k}" for k in KS) + " |", "|---" * (len(KS) + 1) + "|"]
    for arm in arms:
        lines.append(f"| {arm} | " + " | ".join(f"{sum(v) / len(v):.2f}" for v in recall[arm].values()) + " |")
    lines += ["", "Edited pages found in the top 10:", "",
              "| Docs PR | edited pages | " + " | ".join(arms) + " |", "|---" * (len(arms) + 2) + "|"]
    for cid, n, row in rows:
        lines.append(f"| {cid} | {n} | " + " | ".join(str(row[a]) for a in arms) + " |")
    report = "\n".join(lines)
    print(report)
    if args.out:
        args.out.write_text(report + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
