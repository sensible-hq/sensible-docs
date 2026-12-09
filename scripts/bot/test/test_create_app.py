import html
import json
import re
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import create_app as C  # noqa: E402


def test_manifest_asks_only_for_repository_permissions():
    m = C.manifest("sensible-docs-bot", 8765)
    # a repo admin can install an app only without organization or Administration permissions
    assert set(m["default_permissions"]) == {"contents", "pull_requests", "issues", "metadata"}
    assert m["redirect_url"] == "http://localhost:8765/callback"
    assert m["hook_attributes"]["active"] is False
    assert m["public"] is True   # a private app can't be installed on sensible-hq


def test_form_page_posts_the_manifest_intact():
    m = C.manifest('a "quoted" <name>', 1)
    page = C.form_page(m)
    assert 'action="https://github.com/settings/apps/new" method="post"' in page
    value = re.search(r'name="manifest" value="([^"]*)"', page).group(1)
    assert json.loads(html.unescape(value)) == m


def test_save_writes_a_private_key_and_keeps_other_settings(tmp_path):
    d = tmp_path / "bot"
    d.mkdir()
    (d / "config").write_text("DOCS_BOT_REPO=o/r\nDOCS_BOT_APP_ID=1\n")
    (d / "token.json").write_text("{}")
    key = C.save({"id": 42, "slug": "s", "pem": "-----BEGIN KEY-----\n"}, d)
    assert key.read_text().startswith("-----BEGIN")
    assert stat.S_IMODE(key.stat().st_mode) == 0o600 and stat.S_IMODE(d.stat().st_mode) == 0o700
    assert (d / "config").read_text() == "DOCS_BOT_REPO=o/r\nDOCS_BOT_APP_ID=42\n"
    assert not (d / "token.json").exists()     # a token from an older app would be wrong


def test_install_url():
    assert C.install_url({"slug": "sensible-docs-bot"}) == "https://github.com/apps/sensible-docs-bot/installations/new"
