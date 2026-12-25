#!/usr/bin/env python3
"""Delete TikTok posts via Studio (search + row ⋯ menu)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if sys.path and sys.path[0] == str(_SCRIPT_DIR):
    sys.path.pop(0)
_TOOLS = _SCRIPT_DIR.parent
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

from upload_short.safari_cookies import tiktok_uploader_cookies
from upload_short.tiktok_studio_manage import delete_video_by_id


def delete_videos(video_ids: list[str], search_hint: str) -> list[dict[str, str]]:
    from playwright.sync_api import sync_playwright

    from upload_short.tiktok_studio_manage import _headless

    results: list[dict[str, str]] = []
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch(headless=_headless())
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_cookies(tiktok_uploader_cookies())
        page = context.new_page()
        for video_id in video_ids:
            vid = video_id.strip()
            if not vid:
                continue
            ok = delete_video_by_id(page, vid, search_hint=search_hint)
            results.append({"id": vid, "status": "deleted" if ok else "error"})
        browser.close()
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Delete TikTok videos in Studio.")
    parser.add_argument("video_ids", nargs="+")
    parser.add_argument(
        "--search",
        default="",
        help="Studio search box text to narrow the post list (recommended).",
    )
    args = parser.parse_args()
    hint = (args.search or "").strip() or "D.E.R.F."
    print(json.dumps(delete_videos(args.video_ids, hint), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())