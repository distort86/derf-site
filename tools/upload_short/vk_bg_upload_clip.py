#!/usr/bin/env python3
"""Upload one VK clip via API + Safari session token (no window activate)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Running as `python tools/upload_short/…py` puts this dir on sys.path[0] and shadows stdlib `http`.
_script_dir = str(Path(__file__).resolve().parent)
if sys.path and sys.path[0] == _script_dir:
    sys.path.pop(0)

import httpx

_REPO = Path(__file__).resolve().parents[2]
_SCRIPTS = _REPO / "brand" / "promo" / "scripts"
if str(_REPO / "tools") not in sys.path:
    sys.path.insert(0, str(_REPO / "tools"))

from upload_short.caption import Caption
from upload_short.vk import VkClipsClient

GROUP_ID = 211531138
TOKEN_JS = r"""
(function () {
  var html = document.documentElement.innerHTML;
  var m = html.match(/access_token["']?\s*[:=]\s*["'](vk1\.a\.[^"']+)/);
  if (!m) return "";
  return m[1];
})()
"""


def safari_vk_user_token() -> str:
    """Return a user access_token from an open vk.ru/derfmusic Safari tab."""
    from upload_short.safari_js import run_safari_js

    token = run_safari_js(TOKEN_JS, "vk")
    if not token.startswith("vk1.a."):
        raise RuntimeError("no user access_token in background Safari VK tab")
    return token


def upload_vk_clip_from_safari(mp4: Path, caption_path: Path) -> dict[str, str]:
    payload = json.loads(caption_path.read_text(encoding="utf-8"))
    caption = Caption(
        title=str(payload["title"]),
        description=str(payload["description"]),
        full_video=str(payload["full_video"]),
    )
    token = safari_vk_user_token()
    with httpx.Client(timeout=120) as http:
        client = VkClipsClient(http=http, access_token=token, group_id=GROUP_ID)
        result = client.upload(mp4, caption)
    return {"url": result.url, "id": result.id}


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: vk_bg_upload_clip.py <mp4> <caption.json>", file=sys.stderr)
        return 2
    mp4 = Path(sys.argv[1])
    caption_path = Path(sys.argv[2])
    if not mp4.is_file():
        print(f"missing file: {mp4}", file=sys.stderr)
        return 2
    print(json.dumps(upload_vk_clip_from_safari(mp4, caption_path), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())