#!/usr/bin/env python3
"""Save a changelog's live body from readme.io to a file, so edits Frances made in the ReadMe editor are the base.

Usage:
  pull_changelog.py <slug> <file>

Writes the body to <file> and prints the slug, its last update time, and whether it's hidden. Requires README_API_KEY
(sources ~/.bashrc if not set), as publish_changelog.py does.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_changelog as p  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    slug, out = sys.argv[1], Path(sys.argv[2])
    entry = p.fetch_changelog(slug, p.make_auth_header(p.get_api_key()))
    out.write_text(entry["body"])
    print(f"Saved {slug} to {out} (updated {entry.get('updatedAt')}, hidden: {entry.get('hidden')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
