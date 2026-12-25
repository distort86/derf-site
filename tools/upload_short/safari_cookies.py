"""Read logged-in Safari cookies for derf upload fallbacks (no Assistive Access)."""

from __future__ import annotations

import http.cookiejar
from typing import Iterable

from upload_short.errors import UploadError


def _require_browser_cookie3():
    try:
        import browser_cookie3
    except ImportError as exc:
        raise UploadError(
            "install browser-cookie3 in brand/short-clips/.venv for Safari session uploads"
        ) from exc
    return browser_cookie3


def safari_cookies_for_domain(domain: str) -> http.cookiejar.CookieJar:
    """Return Safari cookies whose domain contains ``domain``."""
    browser_cookie3 = _require_browser_cookie3()
    jar = http.cookiejar.CookieJar()
    for cookie in browser_cookie3.safari(domain_name=domain):
        jar.set_cookie(cookie)
    return jar


def safari_sessionid(domain: str, *, cookie_name: str = "sessionid") -> str:
    """Return one named cookie value from Safari."""
    browser_cookie3 = _require_browser_cookie3()
    for cookie in browser_cookie3.safari(domain_name=domain):
        if cookie.name == cookie_name:
            return str(cookie.value)
    raise UploadError(f"Safari has no {cookie_name} for {domain}; open the site in Safari and sign in")


def tiktok_uploader_cookies() -> list:
    """Build ``tiktok_uploader.types.Cookie`` rows from Safari."""
    from tiktok_uploader.types import Cookie

    browser_cookie3 = _require_browser_cookie3()
    rows: list[Cookie] = []
    for raw in browser_cookie3.safari(domain_name="tiktok.com"):
        rows.append(
            Cookie(
                name=raw.name,
                value=raw.value,
                domain=raw.domain,
                path=raw.path or "/",
            )
        )
    if not rows:
        raise UploadError("no TikTok cookies in Safari; open tiktok.com in Safari while logged in as @derfmusic")
    return rows