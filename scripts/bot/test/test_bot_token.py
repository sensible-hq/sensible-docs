import base64
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bot_token as B  # noqa: E402


def unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


@pytest.fixture
def key(tmp_path):
    k = tmp_path / "key.pem"
    subprocess.run(["openssl", "genrsa", "-out", str(k), "2048"], check=True, capture_output=True)
    pub = tmp_path / "pub.pem"
    subprocess.run(["openssl", "rsa", "-in", str(k), "-pubout", "-out", str(pub)], check=True, capture_output=True)
    return k, pub


def test_jwt_claims_and_signature_verify(key, tmp_path):
    k, pub = key
    tok = B.jwt("12345", str(k), now=1_000_000)
    header, payload, sig = tok.split(".")
    assert json.loads(unb64(header)) == {"alg": "RS256", "typ": "JWT"}
    assert json.loads(unb64(payload)) == {"iat": 999_940, "exp": 1_000_540, "iss": "12345"}
    (tmp_path / "sig").write_bytes(unb64(sig))
    (tmp_path / "msg").write_bytes(f"{header}.{payload}".encode())
    ok = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(pub), "-signature", str(tmp_path / "sig"),
                         str(tmp_path / "msg")], capture_output=True, text=True)
    assert "Verified OK" in ok.stdout


def test_cached_token_is_reused_until_five_minutes_before_expiry(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "CONFIG_DIR", tmp_path)
    (tmp_path / "token.json").write_text(json.dumps({"token": "cached", "expires": 10_000, "repo": "o/r"}))
    s = {"DOCS_BOT_REPO": "o/r", "DOCS_BOT_APP_ID": "1", "DOCS_BOT_KEY": "unused"}
    assert B.token(s, now=9_000) == "cached"
    calls = []
    monkeypatch.setattr(B, "jwt", lambda *a: "jwt")
    monkeypatch.setattr(B, "call", lambda m, p, b: calls.append(p) or (
        {"id": 7} if m == "GET" else {"token": "fresh", "expires_at": "2026-12-02T23:00:00Z"}))
    assert B.token(s, now=9_800) == "fresh"
    assert calls == ["/repos/o/r/installation", "/app/installations/7/access_tokens"]


def test_unconfigured_bot_exits_2_instead_of_falling_back(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(B, "CONFIG_DIR", tmp_path)
    for k in ("DOCS_BOT_APP_ID", "DOCS_BOT_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert B.main() == 2
    assert "isn't configured" in capsys.readouterr().err


def test_config_file_and_environment(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "CONFIG_DIR", tmp_path)
    (tmp_path / "config").write_text("# comment\nDOCS_BOT_APP_ID=42\nDOCS_BOT_REPO=o/r\n")
    monkeypatch.setenv("DOCS_BOT_REPO", "env/wins")
    s = B.settings()
    assert (s["DOCS_BOT_APP_ID"], s["DOCS_BOT_REPO"]) == ("42", "env/wins")
    assert s["DOCS_BOT_KEY"] == str(tmp_path / "private-key.pem")
