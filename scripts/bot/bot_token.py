#!/usr/bin/env python3
"""Print a GitHub installation token for the docs bot, so gh can act as the bot instead of Frances.

The bot is a GitHub App installed on sensible-docs. This script signs a JWT with the app's private
key, exchanges it for a 1-hour installation token, and caches the token until 5 minutes before it
expires. Standard library and the openssl CLI only.

Environment, or the same keys in ~/.config/sensible-docs-bot/config (KEY=value lines):
  DOCS_BOT_APP_ID     the app's ID, from its settings page
  DOCS_BOT_KEY        path to its private key (.pem); default ~/.config/sensible-docs-bot/private-key.pem
  DOCS_BOT_REPO       repo the app is installed on; default sensible-hq/sensible-docs

Exit 2 when the bot isn't configured, so callers fail loudly rather than fall back to Frances's token.
"""

import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("DOCS_BOT_CONFIG_DIR", Path.home() / ".config" / "sensible-docs-bot"))
API = "https://api.github.com"


def settings() -> dict:
    out = {"DOCS_BOT_KEY": str(CONFIG_DIR / "private-key.pem"), "DOCS_BOT_REPO": "sensible-hq/sensible-docs"}
    f = CONFIG_DIR / "config"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = os.path.expanduser(v.strip())
    out.update({k: v for k, v in os.environ.items() if k.startswith("DOCS_BOT_")})
    return out


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def jwt(app_id: str, key: str, now: int) -> str:
    """An RS256 JWT for the app, valid 9 minutes, backdated 60 seconds for clock drift."""
    header = b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    payload = b64(json.dumps({"iat": now - 60, "exp": now + 540, "iss": app_id}).encode())
    signing_input = f"{header}.{payload}".encode()
    sig = subprocess.run(["openssl", "dgst", "-sha256", "-sign", key], input=signing_input,
                         capture_output=True, check=True).stdout
    return f"{header}.{payload}.{b64(sig)}"


def call(method: str, path: str, bearer: str) -> dict:
    req = urllib.request.Request(API + path, method=method, headers={
        "Authorization": f"Bearer {bearer}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "sensible-docs-bot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def token(s: dict, now: int | None = None) -> str:
    now = int(time.time()) if now is None else now
    cache = CONFIG_DIR / "token.json"
    if cache.exists():
        c = json.loads(cache.read_text())
        if c.get("repo") == s["DOCS_BOT_REPO"] and c.get("expires", 0) - 300 > now:
            return c["token"]
    app_jwt = jwt(s["DOCS_BOT_APP_ID"], s["DOCS_BOT_KEY"], now)
    inst = call("GET", f"/repos/{s['DOCS_BOT_REPO']}/installation", app_jwt)
    resp = call("POST", f"/app/installations/{inst['id']}/access_tokens", app_jwt)
    expires = int(time.mktime(time.strptime(resp["expires_at"], "%Y-%m-%dT%H:%M:%SZ"))) - time.timezone
    cache.write_text(json.dumps({"token": resp["token"], "expires": expires, "repo": s["DOCS_BOT_REPO"]}))
    cache.chmod(0o600)
    return resp["token"]


def main() -> int:
    s = settings()
    if not s.get("DOCS_BOT_APP_ID") or not Path(s["DOCS_BOT_KEY"]).exists():
        print(f"docs bot isn't configured: set DOCS_BOT_APP_ID and put the private key at {s['DOCS_BOT_KEY']} "
              f"(see scripts/bot/README.md)", file=sys.stderr)
        return 2
    print(token(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
