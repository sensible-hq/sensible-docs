#!/usr/bin/env python3
"""Check every link in a changelog draft: internal format, a page for each slug, and a heading for each anchor.

Usage:
  check_links.py <draft.md>

Every link must be `[text](doc:slug)`, `[text](doc:slug#anchor)`, or `[text](ref:slug)`. ReadMe renders
`reference:slug` as a dead link, so it fails. A doc slug is a file
name under docs/, or a folder name for an index.md; a reference slug is a file name under reference/. An anchor must
match a heading on that page. Also reports bare URLs, `DOC LINK NEEDED` markers, and links to pages that are hidden,
which open but aren't in the docs navigation. Exits 1 if any link is wrong, 0 otherwise; hidden pages are reported
but don't fail.
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)\s]*)\)")
TARGET_RE = re.compile(r"(doc|ref):([a-z0-9-]+)(?:#([a-z0-9-]+))?$")


def slugs(root: Path) -> dict[str, Path]:
    out = {}
    for f in sorted(root.rglob("*.md")):
        slug = f.parent.name if f.name == "index.md" else f.stem
        out.setdefault(slug, f)
    return out


def anchors(page: Path) -> set[str]:
    heads = re.findall(r"^#+\s+(.*)$", page.read_text(), re.M)
    return {re.sub(r"[^a-z0-9 -]", "", h.lower()).strip().replace(" ", "-") for h in heads}


def check(text: str, repo: Path = REPO) -> tuple[list[str], list[str], list[str]]:
    """The links that passed, the problems, and the notes (hidden pages)."""
    pages = {"doc": slugs(repo / "docs"), "ref": slugs(repo / "reference")}
    ok, problems, notes = [], [], []
    for n, line in enumerate(text.splitlines(), 1):
        for label, target in LINK_RE.findall(line):
            m = TARGET_RE.match(target)
            if target.startswith("reference:"):
                problems.append(f"line {n}: [{label}]({target}) uses reference:, which ReadMe renders as a dead link; "
                                "use ref:")
                continue
            if not m:
                problems.append(f"line {n}: [{label}]({target}) isn't a doc: or ref: link")
                continue
            kind, slug, anchor = m.groups()
            page = pages[kind].get(slug)
            if page is None:
                problems.append(f"line {n}: {target} has no page under {'docs' if kind == 'doc' else 'reference'}")
                continue
            if anchor and anchor not in anchors(page):
                problems.append(f"line {n}: {target} has no heading #{anchor} in {page.relative_to(repo)}")
                continue
            if re.search(r"^hidden:\s*true", page.read_text(), re.M):
                notes.append(f"line {n}: {target} links a hidden page, {page.relative_to(repo)}")
            ok.append(f"{target} -> {page.relative_to(repo)}")
        if "DOC LINK NEEDED" in line:
            problems.append(f"line {n}: DOC LINK NEEDED marker")
        stripped = LINK_RE.sub("", line)
        for url in re.findall(r"https?://\S+", stripped):
            problems.append(f"line {n}: bare URL {url}")
    return ok, problems, notes


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    ok, problems, notes = check(Path(sys.argv[1]).read_text())
    for line in ok:
        print(f"ok   {line}")
    for line in notes:
        print(f"note {line}")
    for line in problems:
        print(f"FAIL {line}")
    print(f"{len(ok)} link(s) ok, {len(problems)} problem(s), {len(notes)} hidden page(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
