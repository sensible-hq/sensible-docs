#!/usr/bin/env python3
"""Replace a changelog's body on readme.io, but only if nobody has changed it since it was pulled.

Usage:
  push_changelog.py <slug> <pulled-file> <edited-file>

<pulled-file> is the body pull_changelog.py saved. If the live body no longer matches it, Frances has saved from the
ReadMe editor since, so the script refuses and changes nothing: pull again and redo the edits on the new body.
Otherwise it PUTs <edited-file>, keeps the title and the hidden flag, and checks the live body matches what it sent.
"""
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import publish_changelog as p  # noqa: E402


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    slug, pulled, edited = sys.argv[1], Path(sys.argv[2]).read_text(), Path(sys.argv[3]).read_text()
    auth = p.make_auth_header(p.get_api_key())
    entry = p.fetch_changelog(slug, auth)
    if entry["body"] != pulled:
        print(f"REFUSED: {slug} changed on readme.io since it was pulled (updated {entry.get('updatedAt')}). "
              "Pull it again and redo the edits.", file=sys.stderr)
        return 1
    payload = {"title": entry["title"], "body": edited, "hidden": entry["hidden"], "type": entry.get("type", "")}
    req = urllib.request.Request(
        f"https://dash.readme.com/api/v1/changelogs/{slug}", data=json.dumps(payload).encode(),
        headers={**p.HEADERS, "Authorization": f"Basic {auth}", "Content-Type": "application/json"}, method="PUT")
    urllib.request.urlopen(req)
    if p.fetch_changelog(slug, auth)["body"] != edited:
        print(f"ERROR: the PUT returned, but {slug}'s live body doesn't match the edited file.", file=sys.stderr)
        return 1
    print(f"Updated {slug} (hidden: {entry['hidden']}). Frances: navigate away from the page and back before "
          "editing; a refresh keeps the editor's old copy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
