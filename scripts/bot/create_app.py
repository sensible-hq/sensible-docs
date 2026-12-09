#!/usr/bin/env python3
"""Register the docs bot GitHub App in two clicks, with GitHub's app manifest flow.

Run it, open the printed localhost URL, and click "Create GitHub App" on the page GitHub shows. GitHub
sends a one-time code back to this script, which trades it for the app's ID and private key and saves
them where bot_token.py reads them. Then install the app on sensible-docs from the printed link.

The app is registered under your personal account, with repository permissions only, so a repo admin
can install it without an org owner (see scripts/bot/README.md).

Usage: create_app.py [--name NAME] [--port PORT]
"""

import argparse
import html
import json
import sys
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot_token as B  # noqa: E402

REPO_URL = "https://github.com/sensible-hq/sensible-docs"


def manifest(name: str, port: int) -> dict:
    return {
        "name": name,
        "url": REPO_URL,
        "description": "Opens docs PRs and posts comments for Claude Code sessions, so Frances can review them.",
        # public lets an account other than the owner install it; a private app installs only on your own
        # account, so sensible-hq would never be offered. Installing grants nothing to anyone else.
        "public": True,
        "redirect_url": f"http://localhost:{port}/callback",
        "hook_attributes": {"url": REPO_URL, "active": False},
        "default_permissions": {"contents": "write", "pull_requests": "write", "issues": "write",
                                "metadata": "read"},
        "default_events": [],
    }


def form_page(m: dict) -> str:
    """A page that posts the manifest to GitHub; the manifest flow only accepts a form POST."""
    return f"""<!doctype html><title>Create the docs bot</title>
<form id="f" action="https://github.com/settings/apps/new" method="post">
<input type="hidden" name="manifest" value="{html.escape(json.dumps(m))}">
<p>Sending the docs bot's settings to GitHub…</p><button>Continue to GitHub</button></form>
<script>document.getElementById("f").submit()</script>"""


def exchange(code: str) -> dict:
    req = urllib.request.Request(f"{B.API}/app-manifests/{urllib.parse.quote(code)}/conversions", method="POST",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "sensible-docs-bot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def save(app: dict, config_dir: Path) -> Path:
    """Write the private key and the app ID where bot_token.py reads them, readable only by you."""
    config_dir.mkdir(parents=True, exist_ok=True)
    config_dir.chmod(0o700)
    key = config_dir / "private-key.pem"
    key.write_text(app["pem"])
    key.chmod(0o600)
    cfg = config_dir / "config"
    lines = [l for l in (cfg.read_text().splitlines() if cfg.exists() else []) if not l.startswith("DOCS_BOT_APP_ID=")]
    cfg.write_text("\n".join(lines + [f"DOCS_BOT_APP_ID={app['id']}"]) + "\n")
    cfg.chmod(0o600)
    (config_dir / "token.json").unlink(missing_ok=True)
    return key


def install_url(app: dict) -> str:
    return f"https://github.com/apps/{app['slug']}/installations/new"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="sensible-docs-bot", help="must be unique across GitHub; editable on GitHub's page")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    m = manifest(args.name, args.port)
    done: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, body: str, status: int = 200):
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode())

        def do_GET(self):
            url = urllib.parse.urlparse(self.path)
            if url.path == "/":
                return self.reply(form_page(m))
            if url.path == "/callback":
                code = urllib.parse.parse_qs(url.query).get("code", [""])[0]
                if not code:
                    return self.reply("No code from GitHub.", 400)
                app = exchange(code)
                save(app, B.CONFIG_DIR)
                done.update(app)
                link = install_url(app)
                return self.reply(f'<p>Created <b>{html.escape(app["slug"])}</b>. Now install it on sensible-docs: '
                                  f'<a href="{link}">{link}</a></p><p>You can close this tab.</p>')
            self.reply("Not found", 404)

    server = HTTPServer(("127.0.0.1", args.port), Handler)
    server.timeout = 5
    deadline = time.monotonic() + 600
    print(f"Open http://localhost:{args.port}/ and click Create GitHub App. Waiting up to 10 minutes.", flush=True)
    while not done and time.monotonic() < deadline:
        server.handle_request()
    if not done:
        print("Timed out before GitHub sent the app back. Nothing was saved.", file=sys.stderr)
        return 1
    print(f"Saved app {done['slug']} (ID {done['id']}) to {B.CONFIG_DIR}.")
    print(f"Install it: {install_url(done)} → Only select repositories → sensible-docs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
