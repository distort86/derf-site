"""One-time TikTok OAuth (PKCE) for Content Posting API — stores refresh token on disk."""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_TOOLS_ROOT = _SCRIPT_DIR.parent
# Running as ``tools/upload_short/tiktok_login.py`` puts this folder on sys.path[0]
# and shadows the stdlib ``http`` package (we have ``upload_short/http.py``).
sys.path = [p for p in sys.path if Path(p).resolve() != _SCRIPT_DIR]
if str(_TOOLS_ROOT) not in sys.path:
    sys.path.insert(0, str(_TOOLS_ROOT))

import hashlib
import json
import os
import secrets
import ssl
import subprocess
import threading
import time
import urllib.parse
from base64 import urlsafe_b64encode
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx

from upload_short.host_env import DEFAULT_TIKTOK_TOKEN_FILE, load_upload_short_env

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
# Web Login Kit rejects localhost; use derfband.com bridge → 127.0.0.1:8765.
DEFAULT_REDIRECT_URI = "https://derfband.com/tiktok-oauth/callback"
LOCAL_CALLBACK_HTTPS = "https://127.0.0.1:8765/callback"
def oauth_scopes() -> str:
    """Scopes must match exactly what is enabled on the TikTok app (Login Kit + products)."""
    return (
        os.environ.get("TIKTOK_SCOPES")
        or "user.info.basic,video.upload,video.manage"
    ).strip()
_LOCAL_TLS_CERT = Path.home() / ".config/derf/tiktok-oauth-local.crt"
_LOCAL_TLS_KEY = Path.home() / ".config/derf/tiktok-oauth-local.key"


def redirect_uri() -> str:
    """Return the OAuth redirect URI (must match the TikTok app settings exactly)."""
    return (os.environ.get("TIKTOK_REDIRECT_URI") or DEFAULT_REDIRECT_URI).strip()


def ensure_local_tls_material() -> tuple[Path, Path]:
    """Create a long-lived self-signed cert for the local HTTPS callback if missing."""
    if _LOCAL_TLS_CERT.is_file() and _LOCAL_TLS_KEY.is_file():
        return _LOCAL_TLS_CERT, _LOCAL_TLS_KEY
    _LOCAL_TLS_CERT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-keyout",
            str(_LOCAL_TLS_KEY),
            "-out",
            str(_LOCAL_TLS_CERT),
            "-days",
            "825",
            "-nodes",
            "-subj",
            "/CN=127.0.0.1",
            "-addext",
            "subjectAltName=DNS:localhost,IP:127.0.0.1",
        ],
        check=True,
        stderr=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
    )
    _LOCAL_TLS_KEY.chmod(0o600)
    _LOCAL_TLS_CERT.chmod(0o644)
    return _LOCAL_TLS_CERT, _LOCAL_TLS_KEY


class _OAuthHandler(BaseHTTPRequestHandler):
    code: str | None = None
    error: str | None = None

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/callback":
            self.send_error(404)
            return
        params = urllib.parse.parse_qs(parsed.query)
        code = (params.get("code") or [""])[0]
        error = (params.get("error") or [""])[0]
        if error:
            type(self).error = error
            self.send_response(400)
            self.end_headers()
            self.wfile.write(f"TikTok auth error: {error}".encode())
            return
        if code:
            type(self).code = code
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"TikTok authorised. Return to the terminal.")

    def log_message(self, *_args: object) -> None:
        return


def main() -> int:
    load_upload_short_env()
    client_key = (os.environ.get("TIKTOK_CLIENT_KEY") or "").strip()
    client_secret = (os.environ.get("TIKTOK_CLIENT_SECRET") or "").strip()
    if not client_key or not client_secret:
        print(
            "Set TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET in "
            f"{Path.home() / '.config/derf/upload-short.env'}",
            file=sys.stderr,
        )
        return 2

    verifier = secrets.token_urlsafe(48)
    challenge = urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    redirect = redirect_uri()
    parsed_redirect = urllib.parse.urlparse(redirect)
    if parsed_redirect.scheme != "https":
        print(
            "TikTok Login Kit requires an https redirect URI. "
            f"Use {DEFAULT_REDIRECT_URI} or set TIKTOK_REDIRECT_URI.",
            file=sys.stderr,
        )
        return 2

    state = secrets.token_urlsafe(16)
    params = {
        "client_key": client_key,
        "scope": oauth_scopes(),
        "response_type": "code",
        "redirect_uri": redirect,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"

    loopback = urllib.parse.urlparse(LOCAL_CALLBACK_HTTPS)
    host = loopback.hostname or "127.0.0.1"
    port = loopback.port or 8765
    cert_path, key_path = ensure_local_tls_material()
    _OAuthHandler.code = None
    _OAuthHandler.error = None
    server = HTTPServer((host, port), _OAuthHandler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))
    server.socket = context.wrap_socket(server.socket, server_side=True)
    server.timeout = 1.0

    def serve_until_code() -> None:
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline and not _OAuthHandler.code and not _OAuthHandler.error:
            server.handle_request()

    thread = threading.Thread(target=serve_until_code, daemon=True)
    thread.start()
    time.sleep(0.4)

    print(f"Registered redirect: {redirect}")
    print(
        f"Listening on {LOCAL_CALLBACK_HTTPS} — keep this terminal open until Safari finishes.\n"
        "After TikTok redirects via derfband.com, allow the self-signed certificate on 127.0.0.1 once.\n"
    )
    print(f"Opening Safari:\n{url}\n")
    _open_in_safari(url)

    thread.join(timeout=305)
    code = _OAuthHandler.code
    if _OAuthHandler.error:
        print(f"TikTok returned error: {_OAuthHandler.error}", file=sys.stderr)
        return 2
    if not code:
        print(
            "No authorisation code received. "
            "Run this script first, then complete login in Safari (do not open the authorize URL alone).",
            file=sys.stderr,
        )
        return 2

    with httpx.Client(timeout=60.0) as http:
        response = http.post(
            TOKEN_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "client_key": client_key,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect,
                "code_verifier": verifier,
            },
        )
        payload = response.json()
    if not isinstance(payload, dict):
        print("Unexpected token response.", file=sys.stderr)
        return 2
    token_block = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    refresh = str(token_block.get("refresh_token") or "").strip()
    if not refresh:
        print("Token response had no refresh_token.", file=sys.stderr)
        print(json.dumps(payload, indent=2), file=sys.stderr)
        return 2

    out = Path(os.environ.get("TIKTOK_TOKEN_FILE") or DEFAULT_TIKTOK_TOKEN_FILE)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"refresh_token": refresh}, indent=2) + "\n", encoding="utf-8")
    out.chmod(0o600)
    print(f"Saved refresh token to {out}")
    return 0


def _open_in_safari(url: str) -> None:
    """Open ``url`` in Safari on macOS without stealing focus (``open -g``)."""
    if sys.platform == "darwin":
        subprocess.run(["open", "-g", "-a", "Safari", url], check=False)
        return
    print(url, file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())