#!/usr/bin/env python3
"""Audit one VK community clip: stats, wall presence, video-tab listing."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_TOOLS = _SCRIPT_DIR.parent
if sys.path and Path(sys.path[0]).resolve() == _SCRIPT_DIR:
    sys.path.pop(0)
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

import httpx

from upload_short.errors import UploadError
from upload_short.host_env import load_upload_short_env
from upload_short.vk_safari_token import read_vk_user_token_from_safari, sync_vk_upload_token_to_env

_DEFAULT_GROUP = 211531138


def _parse_clip_ref(ref: str) -> tuple[int, int]:
    """Return ``(owner_id, video_id)`` for ``-211531138_456239209`` or clip URL tail."""
    raw = ref.strip()
    m = re.search(r"(-?\d+)_(\d+)", raw)
    if not m:
        raise UploadError(f"cannot parse VK clip ref: {ref!r}")
    return int(m.group(1)), int(m.group(2))


def _vk_call(http: httpx.Client, token: str, method: str, **params: object) -> dict | list | None:
    payload = params.copy()
    payload["access_token"] = token
    payload["v"] = "5.199"
    response = http.get(f"https://api.vk.com/method/{method}", params=payload)
    data = response.json()
    if "error" in data:
        err = data["error"]
        raise UploadError(f"VK {method}: {err.get('error_msg')} ({err.get('error_code')})")
    return data.get("response")


def audit_clip(
    clip_ref: str,
    *,
    group_id: int = _DEFAULT_GROUP,
    wall_scan: int = 40,
    list_scan: int = 50,
    refresh_token: bool = True,
) -> dict:
    """Return visibility and metrics for one published clip."""
    load_upload_short_env()
    owner_id, video_id = _parse_clip_ref(clip_ref)
    token = read_vk_user_token_from_safari(reload=refresh_token)
    sync_vk_upload_token_to_env(token)
    videos_key = f"{owner_id}_{video_id}"

    with httpx.Client(timeout=60) as http:
        got = _vk_call(http, token, "video.get", videos=videos_key)
        items = (got or {}).get("items", []) if isinstance(got, dict) else []
        clip = items[0] if items else {}

        listed = _vk_call(http, token, "video.get", owner_id=owner_id, count=list_scan, sort=0)
        list_items = (listed or {}).get("items", []) if isinstance(listed, dict) else []
        rank = next((i for i, row in enumerate(list_items) if row.get("id") == video_id), None)

        wall = _vk_call(http, token, "wall.get", owner_id=owner_id, count=wall_scan, filter="owner")
        posts = (wall or {}).get("items", []) if isinstance(wall, dict) else []
        wall_hits: list[dict] = []
        for post in posts:
            for attach in post.get("attachments") or []:
                if attach.get("type") != "video":
                    continue
                video = attach.get("video") or {}
                if video.get("id") == video_id:
                    wall_hits.append(
                        {
                            "post_id": post.get("id"),
                            "date": post.get("date"),
                            "views": video.get("views"),
                        }
                    )
            text = post.get("text") or ""
            if str(video_id) in text or f"clip{owner_id}_{video_id}" in text.replace("-", ""):
                wall_hits.append({"post_id": post.get("id"), "text_mentions_clip": True})

    likes = clip.get("likes")
    like_count = likes.get("count") if isinstance(likes, dict) else likes
    return {
        "clip_ref": videos_key,
        "url": f"https://vkvideo.ru/clip{owner_id}_{video_id}",
        "type": clip.get("type"),
        "views": clip.get("views"),
        "likes": like_count,
        "comments": clip.get("comments"),
        "description_preview": (clip.get("description") or "")[:160],
        "has_preview_image": bool(clip.get("image")),
        "on_group_video_list": rank is not None,
        "rank_in_recent_video_get": rank,
        "video_list_scanned": len(list_items),
        "wall_post_attachments": wall_hits,
        "wall_posts_scanned": len(posts),
        "note": (
            "Clips uploaded with wallpost=0 are expected to be absent from the community wall; "
            "they still resolve via video.get and the public clip URL. "
            "video.get owner list often omits short_video rows — use the clip URL or VK Clips tab in UI."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit one VK clip (Safari user token).")
    parser.add_argument("clip", help="e.g. -211531138_456239209 or clip URL tail")
    parser.add_argument("--no-reload", action="store_true", help="Do not reload the Safari VK tab")
    try:
        args = parser.parse_args(argv)
        report = audit_clip(args.clip, refresh_token=not args.no_reload)
    except (UploadError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())