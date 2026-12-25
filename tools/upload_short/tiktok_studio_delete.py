#!/usr/bin/env python3
"""Delete TikTok posts via Studio + Safari cookies (headless Playwright)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if sys.path and sys.path[0] == str(_SCRIPT_DIR):
    sys.path.pop(0)
_TOOLS = _SCRIPT_DIR.parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from upload_short.errors import UploadError
from upload_short.safari_cookies import tiktok_uploader_cookies

CONTENT_URL = "https://www.tiktok.com/tiktokstudio/content?tab=post&lang=en"


def delete_videos_in_studio(video_ids: list[str]) -> list[dict[str, str]]:
    from playwright.sync_api import sync_playwright

    cookies_list = tiktok_uploader_cookies()
    headless = (os.environ.get("TIKTOK_PLAYWRIGHT_HEADLESS") or "true").strip().lower() not in ("0", "false", "no")
    results: list[dict[str, str]] = []
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch(headless=headless)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_cookies(cookies_list)
        page = context.new_page()
        for video_id in video_ids:
            vid = video_id.strip()
            if not vid:
                continue
            try:
                page.goto(f"{CONTENT_URL}&item_id={vid}", wait_until="domcontentloaded")
                time.sleep(5)
                page.evaluate("document.querySelectorAll('[class*=\"Modal\"]').forEach(n=>n.remove())")
                clicked = page.evaluate(
                    """() => {
                    const buttons = Array.from(document.querySelectorAll('button, [role="button"]'));
                    const del = buttons.find(b => /delete/i.test(b.innerText || ''));
                    if (del) { del.click(); return 'delete'; }
                    const more = buttons.find(b => /more/i.test(b.innerText || '') || /options/i.test(b.innerText || ''));
                    if (more) { more.click(); return 'more'; }
                    return '';
                }"""
                )
                if clicked == "more":
                    time.sleep(1)
                    page.evaluate(
                        """() => {
                        const items = Array.from(document.querySelectorAll('button, [role="menuitem"]'));
                        const del = items.find(b => /delete/i.test(b.innerText || ''));
                        if (del) del.click();
                    }"""
                    )
                time.sleep(1)
                page.evaluate(
                    """() => {
                    const buttons = Array.from(document.querySelectorAll('button'));
                    const confirm = buttons.reverse().find(b => /^delete$/i.test((b.innerText || '').trim()));
                    if (confirm) confirm.click();
                }"""
                )
                time.sleep(3)
                results.append({"id": vid, "status": "deleted"})
            except Exception as exc:
                results.append({"id": vid, "status": "error", "detail": str(exc)})
        browser.close()
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("video_ids", nargs="+")
    args = parser.parse_args()
    print(json.dumps(delete_videos_in_studio(args.video_ids), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
