"""Tests for scripts/doc_search/docindex.py: chunking, and keeping the index fresh without re-embedding.

A fake embedder stands in for fastembed and records every text it embeds, so each test can assert exactly
what a refresh had to embed.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import docindex  # noqa: E402
from docindex import Chunk, EmbeddingCache, Index, chunk_markdown, chunk_openapi, slugify, windows  # noqa: E402

PAGE = """---
title: Multicolumn
metadata:
  description: Sort text lines into columns instead of across the full page width.
---
Use this preprocessor for documents containing columns of text, such as research papers and newsletters.

# Parameters

| key | value |
| --- | --- |
| minGutterArea | number in square inches |

```json
{
  # not a heading, because it sits in a code fence
  "type": "multicolumn"
}
```

## Notes

Sensible detects gutters between columns and ignores a gutter smaller than the minimum area.
"""


class FakeEmbedder:
    def __init__(self):
        self.seen: list[str] = []

    def __call__(self, texts):
        self.seen.extend(texts)
        return [[float(b) for b in hashlib.sha256(t.encode()).digest()[:8]] for t in texts]


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@pytest.fixture
def world(tmp_path):
    root = tmp_path / "repo"
    write(root, "docs/pre/multicolumn.md", PAGE)
    write(root, "docs/pre/ocr.md", "---\ntitle: OCR\n---\nSensible runs OCR on scanned pages and on photos of documents.\n")
    return root, Index(root / ".cache/doc-search/m", "fake/model"), EmbeddingCache(tmp_path / "home/embeddings.sqlite")


def test_chunks_split_at_headings_outside_code_fences():
    chunks = chunk_markdown("docs/pre/multicolumn.md", PAGE)
    headings = [c.heading for c in chunks]
    assert headings == ["Multicolumn", "Multicolumn", "Multicolumn > Parameters",
                        "Multicolumn > Parameters > Notes"]
    assert chunks[0].anchor == "" and "full page width" in chunks[0].text  # page summary from front matter
    assert "# not a heading" in chunks[2].text
    assert chunks[3].anchor == "notes"


def test_hidden_pages_are_kept_and_labeled():
    chunks = chunk_markdown("docs/x.md", "---\ntitle: Draft\nhidden: true\n---\nA draft page about tables that span pages.\n")
    assert chunks[0].heading == "Draft (hidden page)" and chunks[0].hidden


def test_short_section_merges_into_the_next():
    chunks = chunk_markdown("docs/x.md", "---\ntitle: T\n---\n# Examples\n\n## Example one\n\n" + "Body text. " * 10)
    assert len(chunks) == 1
    assert chunks[0].heading == "T > Examples > Example one" and "Examples" in chunks[0].text


def test_windows_split_long_sections_at_paragraphs():
    body = "\n\n".join(["word " * 100] * 10)  # 10 paragraphs of 500 characters, two per window
    pieces = windows(body, size=1500)
    assert len(pieces) == 5 and all(len(p) <= 1500 for p in pieces)
    assert all(len(p) <= 1500 for p in windows("x" * 4000, size=1500))


def test_slugify_matches_readme_anchors():
    assert slugify("Line sorting") == "line-sorting"
    assert slugify("Example: `pageRange` (advanced)") == "example-pagerange-advanced"


def test_openapi_operations_and_described_schemas_become_chunks():
    spec = {"info": {"title": "Extraction"},
            "paths": {"/extract": {"post": {"operationId": "extract-data", "summary": "Extract data",
                                            "parameters": [{"name": "environment", "description": "Config version to use."}]}}},
            "components": {"schemas": {
                "Described": {"properties": {"status": {"description": "Whether the extraction is complete or still running."}}},
                "Bare": {"properties": {"a": {}, "b": {}}}}}}
    chunks = chunk_openapi("reference/openapi_extraction.json", json.dumps(spec))
    assert [c.anchor for c in chunks] == ["extract-data", "components/schemas/Described"]
    assert "environment: Config version" in chunks[0].text


def test_first_refresh_embeds_everything_and_second_embeds_nothing(world):
    root, index, cache = world
    fake = FakeEmbedder()
    stats = index.refresh(root, fake, cache)
    assert stats.rebuilt and stats.changed == 2 and stats.embedded == len(fake.seen) == stats.chunks
    fake.seen.clear()
    stats = Index(index.dir, "fake/model").refresh(root, fake, cache)
    assert (stats.changed, stats.removed, stats.embedded, stats.rebuilt) == (0, 0, 0, False)
    assert fake.seen == []


def test_the_previous_index_supplies_vectors_without_the_shared_cache(world):
    root, index, _ = world
    index.refresh(root, FakeEmbedder(), None)
    write(root, "docs/pre/ocr.md", "---\ntitle: OCR\ndeprecated: false\n---\nSensible runs OCR on scanned pages and on photos of documents.\n")
    fake = FakeEmbedder()
    stats = Index(index.dir, "fake/model").refresh(root, fake, None)
    assert stats.changed == 1 and fake.seen == []  # a front-matter edit changes the file but no chunk's text


def test_editing_a_page_embeds_only_its_new_sections(world):
    root, index, cache = world
    index.refresh(root, FakeEmbedder(), cache)
    write(root, "docs/pre/multicolumn.md", PAGE + "\n## Zebra stripes\n\nRemove alternating row shading from bank statements.\n")
    fake = FakeEmbedder()
    stats = Index(index.dir, "fake/model").refresh(root, fake, cache)
    assert stats.changed == 1 and len(fake.seen) == 1 and "Zebra stripes" in fake.seen[0]


def test_deleted_pages_leave_the_index(world):
    root, index, cache = world
    index.refresh(root, FakeEmbedder(), cache)
    (root / "docs/pre/ocr.md").unlink()
    fresh = Index(index.dir, "fake/model")
    assert fresh.refresh(root, FakeEmbedder(), cache).removed == 1
    assert {c.path for c in fresh.chunks} == {"docs/pre/multicolumn.md"}


def test_a_new_worktree_reuses_the_shared_cache(world, tmp_path):
    root, index, cache = world
    index.refresh(root, FakeEmbedder(), cache)
    other = tmp_path / "other-worktree"
    for f in root.rglob("*.md"):
        write(other, f.relative_to(root).as_posix(), f.read_text())
    fake = FakeEmbedder()
    stats = Index(other / ".cache/doc-search/m", "fake/model").refresh(other, fake, cache)
    assert stats.rebuilt and stats.chunks > 0 and fake.seen == []


def test_a_chunker_change_forces_a_rebuild(world, monkeypatch):
    root, index, cache = world
    index.refresh(root, FakeEmbedder(), cache)
    monkeypatch.setattr(docindex, "CHUNKER_VERSION", docindex.CHUNKER_VERSION + 1)
    stats = Index(index.dir, "fake/model").refresh(root, FakeEmbedder(), cache)
    assert stats.rebuilt and stats.changed == 2


def test_search_ranks_by_similarity_and_caps_sections_per_file(world):
    root, index, _ = world
    index.chunks = [Chunk("a.md", "", "A", "a1"), Chunk("a.md", "x", "A > X", "a2"),
                    Chunk("a.md", "y", "A > Y", "a3"), Chunk("b.md", "", "B", "b1")]
    index.vectors = [[1, 0], [0.9, 0.1], [0.8, 0.2], [0, 1]]
    got = [(c.path, c.anchor) for _, c in index.search([1, 0], k=3, per_file=2)]
    assert got == [("a.md", ""), ("a.md", "x"), ("b.md", "")]


def test_search_skips_hidden_pages_unless_asked(world):
    root, index, _ = world
    index.chunks = [Chunk("draft.md", "", "D (hidden page)", "d", hidden=True), Chunk("pub.md", "", "P", "p")]
    index.vectors = [[1, 0], [0.5, 0.5]]
    assert [c.path for _, c in index.search([1, 0], k=2)] == ["pub.md"]
    assert [c.path for _, c in index.search([1, 0], k=2, include_hidden=True)] == ["draft.md", "pub.md"]


def keyword_world(tmp_path):
    index = Index(tmp_path / "idx", "fake/model")
    index.chunks = [Chunk("ocr.md", "", "OCR", "OCR\n\nSensible runs optical character recognition on scans."),
                    Chunk("lines.md", "", "Lines", "Lines\n\nSensible sorts lines; see splitLines for more on lines, "
                                                       "words, gutters, columns, and the order of text on a page."),
                    Chunk("box.md", "", "Box", "Box\n\nExtract text from bordered boxes."),
                    Chunk("split.md", "", "Split lines", "Split lines\n\nsplitLines takes a range. splitLines splits."),
                    Chunk("draft.md", "", "D (hidden page)", "D\n\nsplitLines draft notes", hidden=True)]
    index.vectors = [[1, 0], [0.8, 0.6], [0.6, 0.8], [0, 1], [0, 1]]
    return index


def test_keyword_mode_ranks_by_score_and_skips_hidden_pages(tmp_path):
    index = keyword_world(tmp_path)
    # split.md says splitLines twice in a short section, so it outranks lines.md, which says it once in a long one.
    assert [c.path for _, c in index.search(query_text="splitLines", mode="keyword")] == ["split.md", "lines.md"]
    got = index.search(query_text="splitLines", mode="keyword", include_hidden=True)
    assert "draft.md" in {c.path for _, c in got}


def test_fused_mode_lifts_a_section_both_rankings_like(tmp_path):
    index = keyword_world(tmp_path)
    assert [c.path for _, c in index.search([1, 0], mode="semantic")][0] == "ocr.md"
    # lines.md is 2nd by meaning and 2nd by keywords, split.md 4th and 1st, ocr.md 1st by meaning only.
    # 2/62 beats 1/64 + 1/61 and 1/61, so fusion puts lines.md first.
    assert [c.path for _, c in index.search([1, 0], query_text="splitLines", mode="fused")][0] == "lines.md"
    # With no words in common, fusion keeps the semantic order.
    assert [c.path for _, c in index.search([1, 0], query_text="zzz", mode="fused")][0] == "ocr.md"


def test_unknown_mode_is_an_error(tmp_path):
    with pytest.raises(ValueError):
        keyword_world(tmp_path).search([1, 0], query_text="x", mode="hybrid")
