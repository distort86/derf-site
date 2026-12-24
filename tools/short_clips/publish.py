"""Preview or publish clips from a rendered set through the upload CLI."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

_REPO = Path(__file__).resolve().parents[2]
_SHORT_CLIPS = _REPO / "brand" / "short-clips"
if str(_SHORT_CLIPS) not in sys.path:
    sys.path.insert(0, str(_SHORT_CLIPS))

from short_clips.video_vf import instagram_square_file_name  # noqa: E402

from tools.short_clips.clip_set import clip_by_file, list_pending
from tools.short_clips.upload import Uploader, upload_short
from tools.short_clips.wave_meta import clip_uid_for_file

PLATFORMS = ("youtube", "vk", "instagram", "tiktok")
PLATFORM_NAMES = frozenset(PLATFORMS)
PUBLISH_LOG_NAME = "publish-log.jsonl"


class PublishError(ValueError):
    """A publish request is incomplete, unconfirmed in the wrong way, or refused."""


def publish_clip(
    set_dir: Path | str,
    platform: str,
    file_name: str,
    caption: str | None = None,
    confirm: bool = False,
    uploader: Uploader | None = None,
) -> dict[str, Any]:
    """Preview or publish one clip.

    Args:
        set_dir: Directory that holds captions.json and out/*.mp4.
        platform: Target platform name.
        file_name: MP4 basename in the set.
        caption: Description to post. Defaults to the captions.json description.
        confirm: When false, return the caption preview and do not upload.
        uploader: Optional upload function used by tests.

    Returns:
        A preview object, or the published url and status.

    Raises:
        PublishError: The platform, caption, or clip row is not allowed.
        ClipSetError: The set directory cannot be read.
    """
    platform_name = _require_platform(platform)
    clip = clip_by_file(set_dir, file_name)
    title, description = _caption_fields(clip, platform_name, caption)
    _require_full_video(description, clip["full_video"])
    upload_path = _upload_media_path(Path(set_dir), clip, platform_name)
    preview = {
        "status": "preview",
        "platform": platform_name,
        "file": clip["file"],
        "upload_file": upload_path.name,
        "title": title,
        "caption": description,
        "full_video": clip["full_video"],
    }
    if not confirm:
        return preview
    return _upload_one(Path(set_dir), platform_name, clip, title, description, uploader)


def publish_set(
    set_dir: Path | str,
    platforms: Iterable[str],
    confirm: bool = False,
    uploader: Uploader | None = None,
) -> dict[str, Any]:
    """Preview or publish every pending clip to each named platform.

    Args:
        set_dir: Directory that holds captions.json and out/*.mp4.
        platforms: Explicit platform list. An empty list is refused.
        confirm: When false, return the caption preview and do not upload.
        uploader: Optional upload function used by tests.

    Returns:
        A preview of platforms and captions, or the published results.

    Raises:
        PublishError: The platform list is empty or names an unknown platform.
        ClipSetError: The set directory cannot be read.
    """
    platform_list = [_require_platform(platform) for platform in platforms]
    if not platform_list:
        raise PublishError("platform list is required")
    pending = list_pending(set_dir)
    preview_clips = [
        {
            "file": clip["file"],
            "title": clip["title"],
            "caption": clip["description"],
            "full_video": clip["full_video"],
        }
        for clip in pending["clips"]
    ]
    for clip in preview_clips:
        _require_full_video(clip["caption"], clip["full_video"])
    preview = {
        "status": "preview",
        "platforms": platform_list,
        "clips": preview_clips,
        "missing": pending["missing"],
    }
    if not confirm:
        return preview
    results = []
    root = Path(set_dir)
    for clip in pending["clips"]:
        for platform_name in platform_list:
            title, description = _caption_fields(clip, platform_name)
            results.append(_upload_one(root, platform_name, clip, title, description, uploader))
    return {"status": "published", "platforms": platform_list, "results": results}


def _caption_fields(
    clip: dict[str, Any],
    platform: str,
    override: str | None = None,
) -> tuple[str, str]:
    if override is not None:
        return clip["title"], override.strip()
    platforms = clip.get("platforms")
    if isinstance(platforms, dict):
        row = platforms.get(platform)
        if isinstance(row, dict):
            title = str(row.get("title") or clip["title"]).strip()
            description = str(row.get("description") or clip["description"]).strip()
            return title, description
    return clip["title"], clip["description"].strip()


def _upload_one(
    set_dir: Path,
    platform: str,
    clip: dict[str, str],
    title: str,
    description: str,
    uploader: Uploader | None,
) -> dict[str, Any]:
    caption = {
        "title": title,
        "description": description,
        "full_video": clip["full_video"],
    }
    media_path = _upload_media_path(set_dir, clip, platform)
    if platform == "youtube":
        from upload_short.wave_guards import require_single_youtube_upload

        require_single_youtube_upload(clip_uid=clip_uid_for_file(set_dir, clip["file"]))
    uploaded = (uploader or upload_short)(platform, media_path, caption)
    record = {
        "url": uploaded["url"],
        "status": "published",
        "platform": platform,
        "file": clip["file"],
        "upload_file": media_path.name,
        "id": uploaded.get("id") or "",
    }
    _append_publish_log(set_dir, record)
    return record


def _append_publish_log(set_dir: Path, record: dict[str, Any]) -> None:
    line = {
        **record,
        "logged_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    log_path = set_dir / PUBLISH_LOG_NAME
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, ensure_ascii=False) + "\n")


def _upload_media_path(set_dir: Path, clip: dict[str, Any], platform: str) -> Path:
    vertical = Path(clip["path"])
    if platform != "instagram":
        return vertical
    square_name = instagram_square_file_name(clip["file"])
    square_path = set_dir / "out" / square_name
    if not square_path.is_file():
        raise PublishError(
            f"Instagram needs a 1:1 export at out/{square_name}; re-run render-set for {clip['file']}"
        )
    return square_path


def _require_platform(platform: str) -> str:
    name = (platform or "").strip().lower()
    if name not in PLATFORM_NAMES:
        raise PublishError(f"platform must be one of {', '.join(PLATFORMS)}")
    return name


def _require_full_video(caption: str, full_video: str) -> None:
    if full_video not in caption:
        raise PublishError("caption must contain the full_video link")
