"""Chunk the docs, keep a per-worktree index of chunk vectors fresh, and rank chunks against a query vector.

Standard library plus PyYAML, so the tests run in CI without the embedding stack. The embedder is passed in:
`search.py` passes fastembed, and the tests pass a fake.

Freshness: every refresh hashes each source file and compares the hash to the manifest stored in the index.
Only added or changed files are chunked again, and only chunks whose text is new are embedded. Vectors come
first from the previous index, then from a shared embedding cache keyed by model and chunk text, so a new
worktree embeds only what its branch changed.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import tempfile
from array import array
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable

import yaml

# Bump when chunking changes what a chunk contains, so every index rebuilds instead of mixing old and new chunks.
CHUNKER_VERSION = 5
WINDOW_CHARS = 1500  # about 400 tokens, under bge's 512-token limit
MIN_BODY_CHARS = 40  # a section shorter than this merges into the next one

HEADING = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\s*\n?", re.S)
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<Image[^>]*/?>", re.S)
LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
TAG = re.compile(r"</?[A-Za-z][^>]*>")
SPACES = re.compile(r"[ \t]+")
BLANKS = re.compile(r"\n{3,}")
TOKEN = re.compile(r"[a-z0-9]+")
STOP = set("a an and are as at be by can do does for from how i if in is it its my of on or the this to vs what "
           "when where which with without you your there into than that".split())
RRF_K = 60  # reciprocal rank fusion constant; 60 is the usual default

Embedder = Callable[[list[str]], list[list[float]]]


@dataclass
class Chunk:
    path: str  # repo-relative source file
    anchor: str  # heading slug, operationId, or schema name; empty for a page summary
    heading: str  # "Page title > Section > Subsection"
    text: str  # what gets embedded and what the snippet comes from
    hidden: bool = False  # from a page with `hidden: true`, which search skips unless asked

    @property
    def key(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()


def slugify(heading: str) -> str:
    s = LINK.sub(r"\1", heading).lower()
    s = re.sub(r"[`*_()\[\]{}:,.!?'\"/\\]", "", s)
    return re.sub(r"\s+", "-", s.strip())


def clean(text: str) -> str:
    text = IMAGE.sub("", text)
    text = LINK.sub(r"\1", text)
    text = TAG.sub("", text)
    text = SPACES.sub(" ", text)
    return BLANKS.sub("\n\n", text).strip()


def windows(body: str, size: int = WINDOW_CHARS) -> list[str]:
    """Split at paragraph boundaries into pieces of at most about `size` characters."""
    if len(body) <= size:
        return [body]
    out, cur = [], ""
    for para in body.split("\n\n"):
        while len(para) > size:  # a single huge paragraph, such as a long code block
            if cur:
                out.append(cur)
                cur = ""
            out.append(para[:size])
            para = para[size:]
        if cur and len(cur) + len(para) + 2 > size:
            out.append(cur)
            cur = para
        else:
            cur = f"{cur}\n\n{para}" if cur else para
    if cur:
        out.append(cur)
    return out


def chunk_markdown(path: str, source: str) -> list[Chunk]:
    meta: dict = {}
    m = FRONT_MATTER.match(source)
    if m:
        try:
            meta = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError:
            meta = {}
        source = source[m.end():]
    title = str(meta.get("title") or Path(path).stem)
    hidden = meta.get("hidden") is True  # indexed anyway, because drafts matter when researching a change
    if hidden:
        title += " (hidden page)"
    description = (meta.get("metadata") or {}).get("description") or meta.get("excerpt") or ""

    chunks = []
    if description:
        chunks.append(Chunk(path, "", title, f"{title}\n\n{description}", hidden))

    # Walk the body line by line, splitting at headings that sit outside code fences.
    sections: list[tuple[list[str], list[str]]] = [([], [])]  # (heading trail, body lines)
    trail: list[tuple[int, str]] = []
    in_fence = False
    for line in source.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
        h = None if in_fence else HEADING.match(line)
        if h:
            level, name = len(h.group(1)), clean(h.group(2))
            trail = [t for t in trail if t[0] < level] + [(level, name)]
            sections.append(([t[1] for t in trail], []))
        else:
            sections[-1][1].append(line)

    pending = ""  # body of a too-short section, carried into the next one
    for i, (heads, lines) in enumerate(sections):
        body = clean("\n".join(lines))
        if pending:
            body = f"{pending}\n\n{body}".strip()
            pending = ""
        if len(body) < MIN_BODY_CHARS and i + 1 < len(sections):
            pending = f"{' > '.join(heads)}\n{body}".strip() if heads else body
            continue
        if not body:
            continue
        heading = " > ".join([title, *heads])
        anchor = slugify(heads[-1]) if heads else ""
        for piece in windows(body):
            chunks.append(Chunk(path, anchor, heading, f"{heading}\n\n{piece}", hidden))
    return chunks


def chunk_openapi(path: str, source: str) -> list[Chunk]:
    try:
        spec = json.loads(source)
    except json.JSONDecodeError:
        return []
    api = (spec.get("info") or {}).get("title") or Path(path).stem
    chunks = []
    for route, ops in (spec.get("paths") or {}).items():
        for verb, op in ops.items():
            if not isinstance(op, dict):
                continue
            params = [f"{p.get('name')}: {p['description']}" for p in op.get("parameters", [])
                      if isinstance(p, dict) and p.get("description")]
            parts = [op.get("summary", ""), op.get("description", ""), *params]
            heading = f"{api} > {verb.upper()} {route}"
            body = clean("\n\n".join(p for p in parts if p))
            for piece in windows(body):
                chunks.append(Chunk(path, op.get("operationId", ""), heading, f"{heading}\n\n{piece}"))
    for name, schema in ((spec.get("components") or {}).get("schemas") or {}).items():
        if not isinstance(schema, dict):
            continue
        props = [f"{k}: {v['description']}" for k, v in (schema.get("properties") or {}).items()
                 if isinstance(v, dict) and v.get("description")]
        heading = f"{api} > schema {name}"
        body = clean("\n\n".join([schema.get("description", ""), *props]).strip())
        if len(body) < MIN_BODY_CHARS:
            continue
        for piece in windows(body):
            chunks.append(Chunk(path, f"components/schemas/{name}", heading, f"{heading}\n\n{piece}"))
    return chunks


def source_files(root: Path) -> list[Path]:
    files = [*root.glob("docs/**/*.md"), *root.glob("reference/**/*.md"), *root.glob("reference/*.json")]
    return sorted(f for f in files if f.is_file())


def chunk_file(root: Path, f: Path) -> list[Chunk]:
    rel = f.relative_to(root).as_posix()
    text = f.read_text(encoding="utf-8", errors="replace")
    return chunk_openapi(rel, text) if f.suffix == ".json" else chunk_markdown(rel, text)


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


def bm25(docs: list[list[str]], query: list[str], k1: float = 1.2, b: float = 0.75) -> list[float]:
    """BM25 score of each tokenized document for the query. Scored at query time, so there's no keyword index."""
    if not docs:
        return []
    avg = sum(map(len, docs)) / len(docs) or 1.0
    df = Counter(t for d in docs for t in set(d))
    n = len(docs)
    idf = {t: math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5)) for t in set(query)}
    scores = []
    for d in docs:
        tf = Counter(d)
        scores.append(sum(idf[t] * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avg))
                          for t in query if t in tf))
    return scores


class EmbeddingCache:
    """Vectors shared across worktrees, keyed by model and chunk text. Identical text always embeds the same."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=30)
        self.db.execute("CREATE TABLE IF NOT EXISTS vec (model TEXT, key TEXT, v BLOB, PRIMARY KEY (model, key))")

    def get(self, model: str, keys: Iterable[str]) -> dict[str, list[float]]:
        out = {}
        for k in keys:
            row = self.db.execute("SELECT v FROM vec WHERE model = ? AND key = ?", (model, k)).fetchone()
            if row:
                out[k] = array("f", row[0]).tolist()
        return out

    def put(self, model: str, items: dict[str, list[float]]) -> None:
        with self.db:
            self.db.executemany("INSERT OR REPLACE INTO vec VALUES (?, ?, ?)",
                                [(model, k, array("f", v).tobytes()) for k, v in items.items()])


@dataclass
class RefreshStats:
    files: int = 0
    changed: int = 0
    removed: int = 0
    chunks: int = 0
    embedded: int = 0
    rebuilt: bool = False


def normalize(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


class Index:
    def __init__(self, index_dir: Path, model: str):
        self.dir = index_dir
        self.model = model
        self.chunks: list[Chunk] = []
        self.vectors: list[list[float]] = []
        self.manifest: dict[str, dict] = {}  # path -> {"hash": ..., "chunks": [i, j)}

    @property
    def _meta(self) -> dict:
        return {"model": self.model, "chunker_version": CHUNKER_VERSION}

    def load(self) -> bool:
        """Load the stored index. Return False when it is missing or was built by another model or chunker."""
        try:
            data = json.loads((self.dir / "index.json").read_text())
            raw = (self.dir / "vectors.f32").read_bytes()
        except (OSError, json.JSONDecodeError):
            return False
        if data.get("meta") != self._meta:
            return False
        self.chunks = [Chunk(**c) for c in data["chunks"]]
        self.manifest = data["manifest"]
        flat = array("f", raw)
        dim = data.get("dim", 0)
        self.vectors = [flat[i * dim:(i + 1) * dim].tolist() for i in range(len(self.chunks))] if dim else []
        return len(self.vectors) == len(self.chunks)

    def save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        dim = len(self.vectors[0]) if self.vectors else 0
        flat = array("f")
        for v in self.vectors:
            flat.extend(v)
        data = {"meta": self._meta, "dim": dim, "manifest": self.manifest, "chunks": [asdict(c) for c in self.chunks]}
        # Write both files to temporary names, then rename, so a reader never sees half an index.
        for name, payload in (("vectors.f32", flat.tobytes()), ("index.json", json.dumps(data).encode())):
            fd, tmp = tempfile.mkstemp(dir=self.dir, prefix=f".{name}.")
            with os.fdopen(fd, "wb") as fh:
                fh.write(payload)
            os.replace(tmp, self.dir / name)

    def refresh(self, root: Path, embed: Embedder, cache: EmbeddingCache | None) -> RefreshStats:
        stats = RefreshStats()
        if not self.load():
            stats.rebuilt = True
            self.chunks, self.vectors, self.manifest = [], [], {}
        known = {c.key: v for c, v in zip(self.chunks, self.vectors)}

        new_chunks: list[Chunk] = []
        new_manifest: dict[str, dict] = {}
        files = source_files(root)
        stats.files = len(files)
        for f in files:
            rel = f.relative_to(root).as_posix()
            digest = hashlib.sha256(f.read_bytes()).hexdigest()
            old = self.manifest.get(rel)
            if old and old["hash"] == digest:
                start, end = old["chunks"]
                file_chunks = self.chunks[start:end]
            else:
                stats.changed += 1
                file_chunks = chunk_file(root, f)
            new_manifest[rel] = {"hash": digest, "chunks": [len(new_chunks), len(new_chunks) + len(file_chunks)]}
            new_chunks.extend(file_chunks)
        stats.removed = len(set(self.manifest) - set(new_manifest))
        stats.chunks = len(new_chunks)

        if not stats.changed and not stats.removed and not stats.rebuilt:
            return stats

        missing = {c.key: c.text for c in new_chunks if c.key not in known}
        if missing and cache:
            known.update(cache.get(self.model, missing))
            missing = {k: t for k, t in missing.items() if k not in known}
        if missing:
            keys = list(missing)
            fresh = {k: normalize(list(v)) for k, v in zip(keys, embed([missing[k] for k in keys]))}
            stats.embedded = len(fresh)
            known.update(fresh)
            if cache:
                cache.put(self.model, fresh)

        self.chunks, self.manifest = new_chunks, new_manifest
        self.vectors = [known[c.key] for c in new_chunks]
        self.save()
        return stats

    def search(self, query_vector: list[float] | None = None, k: int = 8, per_file: int = 2,
               include_hidden: bool = False, query_text: str = "", mode: str = "fused") -> list[tuple[float, Chunk]]:
        """Rank sections. `semantic` ranks by vector similarity, `keyword` by BM25 over the section text, and
        `fused` merges the two rankings by reciprocal rank. Scores compare only within one mode."""
        live = [i for i, c in enumerate(self.chunks) if include_hidden or not c.hidden]
        ranked: list[tuple[float, int]] = []
        if mode in ("semantic", "fused"):
            q = normalize(list(query_vector))
            try:
                import numpy as np
                sims = (np.asarray([self.vectors[i] for i in live], dtype=np.float32)
                        @ np.asarray(q, dtype=np.float32)).tolist()
            except ImportError:
                sims = [sum(a * b for a, b in zip(self.vectors[i], q)) for i in live]
            semantic = sorted(zip(sims, live), key=lambda x: -x[0])
            ranked = semantic
        if mode in ("keyword", "fused"):
            words = bm25([self._tokens()[i] for i in live], tokens(query_text))
            keyword = sorted(((s, i) for s, i in zip(words, live) if s > 0), key=lambda x: -x[0])
            ranked = keyword
        if mode == "fused":
            fused: dict[int, float] = {}
            for ranking in (semantic, keyword):
                for r, (_, i) in enumerate(ranking, 1):
                    fused[i] = fused.get(i, 0.0) + 1 / (RRF_K + r)
            ranked = sorted(((s, i) for i, s in fused.items()), key=lambda x: -x[0])
        elif mode not in ("semantic", "keyword"):
            raise ValueError(f"unknown mode: {mode}")

        out, seen = [], {}
        for score, i in ranked:
            chunk = self.chunks[i]
            if seen.get(chunk.path, 0) >= per_file:
                continue
            seen[chunk.path] = seen.get(chunk.path, 0) + 1
            out.append((score, chunk))
            if len(out) == k:
                break
        return out

    def _tokens(self) -> list[list[str]]:
        if getattr(self, "_token_cache", (None,))[0] is not self.chunks:
            self._token_cache = (self.chunks, [tokens(c.text) for c in self.chunks])
        return self._token_cache[1]
