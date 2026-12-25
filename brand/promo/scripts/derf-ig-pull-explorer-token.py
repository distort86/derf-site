#!/usr/bin/env python3
"""Exchange Graph API Explorer user token → long-lived IG_ACCESS_TOKEN in IG_ENV_FILE."""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

import browser_cookie3
from playwright.sync_api import sync_playwright


def load_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            key, val = line.split("=", 1)
            out[key.strip()] = val.strip()
    return out


def safari_fb_cookies() -> list[dict]:
    rows: list[dict] = []
    for raw in browser_cookie3.safari(domain_name="facebook.com"):
        rows.append(
            {
                "name": raw.name,
                "value": raw.value,
                "domain": raw.domain,
                "path": raw.path or "/",
                "expires": int(raw.expires) if raw.expires else -1,
                "secure": True,
                "sameSite": "None",
            }
        )
    return rows


def read_explorer_token() -> str:
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch(headless=True)
        context = browser.new_context(viewport={"width": 1600, "height": 900})
        context.add_cookies(safari_fb_cookies())
        page = context.new_page()
        page.goto("https://developers.facebook.com/tools/explorer/", wait_until="networkidle", timeout=180_000)
        page.wait_for_timeout(2000)
        for inp in page.locator("input").all():
            val = inp.input_value()
            if val.startswith("EA") and len(val) > 80:
                browser.close()
                return val
        browser.close()
    raise SystemExit(
        "В Graph API Explorer нет маркера (поле пустое). "
        "Нажмите Generate Access Token и пройдите все шаги до «Сохранить»."
    )


def exchange_long_lived(short: str, app_id: str, secret: str) -> tuple[str, list[str]]:
    q = urllib.parse.urlencode(
        {
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": secret,
            "fb_exchange_token": short,
        }
    )
    with urllib.request.urlopen(f"https://graph.facebook.com/v25.0/oauth/access_token?{q}", timeout=60) as resp:
        data = json.loads(resp.read())
    long = data.get("access_token")
    if not long:
        raise SystemExit(f"fb_exchange_token failed: {data}")
    q2 = urllib.parse.urlencode({"input_token": long, "access_token": f"{app_id}|{secret}"})
    with urllib.request.urlopen(f"https://graph.facebook.com/v25.0/debug_token?{q2}", timeout=60) as resp:
        scopes = json.loads(resp.read())["data"].get("scopes", [])
    return long, scopes


def patch_env(env_path: Path, token: str) -> None:
    lines: list[str] = []
    found = False
    for line in env_path.read_text().splitlines():
        if line.startswith("IG_ACCESS_TOKEN="):
            lines.append(f"IG_ACCESS_TOKEN={token}")
            found = True
        else:
            lines.append(line)
    if not found:
        lines.append(f"IG_ACCESS_TOKEN={token}")
    env_path.write_text("\n".join(lines) + "\n")
    os.chmod(env_path, 0o600)

    upload_short = Path.home() / ".config/derf/upload-short.env"
    if upload_short.is_file():
        ul: list[str] = []
        tok_found = False
        for line in upload_short.read_text().splitlines():
            if line.startswith("INSTAGRAM_ACCESS_TOKEN="):
                ul.append(f"INSTAGRAM_ACCESS_TOKEN={token}")
                tok_found = True
            else:
                ul.append(line)
        if not tok_found:
            ul.append(f"INSTAGRAM_ACCESS_TOKEN={token}")
        upload_short.write_text("\n".join(ul) + "\n")


def main() -> int:
    env_path = Path(os.environ.get("IG_ENV_FILE", Path.home() / ".config/instagram-mcp-ai/.env"))
    conf = load_env(env_path)
    app_id = conf.get("IG_APP_ID") or ""
    secret = conf.get("IG_APP_SECRET") or ""
    if not app_id or not secret:
        raise SystemExit("IG_APP_ID / IG_APP_SECRET missing in " + str(env_path))

    short = read_explorer_token()
    long, scopes = exchange_long_lived(short, app_id, secret)
    patch_env(env_path, long)

    need = {
        "instagram_manage_comments",
        "instagram_manage_insights",
        "pages_show_list",
        "pages_read_engagement",
    }
    missing = sorted(need - set(scopes))
    print("IG_ACCESS_TOKEN updated (long-lived).")
    print("Granted scopes:", ", ".join(scopes))
    if missing:
        print("Still missing (повторите Generate в Explorer с этими scopes):", ", ".join(missing))
        return 1
    print("All MCP scopes present. Run: npx -y instagram-mcp-ai@0.8.0 doctor")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())