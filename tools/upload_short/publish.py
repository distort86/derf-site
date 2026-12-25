"""Dispatch one clip upload to the named platform client."""

from __future__ import annotations

from pathlib import Path

import httpx

from upload_short.caption import Caption
from upload_short.credentials import (
    INSTAGRAM_SECRETS,
    VK_SECRETS,
    YOUTUBE_SECRETS,
    require_secrets,
    tiktok_refresh_token,
    vk_group_id,
)
from upload_short.errors import UploadError
from upload_short.files import require_video_file
from upload_short.http import build_client
from upload_short.instagram import InstagramReelsClient
from upload_short.result import UploadResult
from upload_short.tiktok import TikTokClient
from upload_short.vk import VkClipsClient
from upload_short.youtube import YoutubeShortsClient

PLATFORMS = ("youtube", "vk", "instagram", "tiktok")
PLATFORM_NAMES = frozenset(PLATFORMS)


def upload_short(
    platform: str,
    file_path: str | Path,
    caption: Caption,
    cover: str | Path | None = None,
    *,
    dry_run: bool = False,
    http: httpx.Client | None = None,
) -> UploadResult:
    """Upload one clip, or validate the inputs when ``dry_run`` is true.

    Args:
        platform: One of ``youtube``, ``vk``, ``instagram``, or ``tiktok``.
        file_path: Local MP4.
        caption: Title, description, and full-video link.
        cover: Optional cover file or public cover URL.
        dry_run: When true, skip credentials and network calls.
        http: Optional HTTP client used by tests.

    Returns:
        The published URL and id, or empty values for a dry run.

    Raises:
        UploadError: The platform, file, caption, secrets, or platform call is unusable.
    """
    if platform not in PLATFORM_NAMES:
        raise UploadError(f"unknown platform: {platform}")
    require_video_file(file_path)
    if dry_run:
        return UploadResult(url="", id="")
    owns_http = http is None
    client = http or build_client()
    try:
        return _live_upload(platform, file_path, caption, cover, client)
    finally:
        if owns_http:
            client.close()


def _live_upload(
    platform: str,
    file_path: str | Path,
    caption: Caption,
    cover: str | Path | None,
    http: httpx.Client,
) -> UploadResult:
    if platform == "youtube":
        secrets = require_secrets(YOUTUBE_SECRETS)
        return YoutubeShortsClient(
            http=http,
            client_id=secrets["YOUTUBE_CLIENT_ID"],
            client_secret=secrets["YOUTUBE_CLIENT_SECRET"],
            refresh_token=secrets["YOUTUBE_REFRESH_TOKEN"],
        ).upload(file_path, caption, cover)
    if platform == "vk":
        return _upload_vk(file_path, caption, cover, http)
    if platform == "instagram":
        return _upload_instagram(file_path, caption, cover, http)
    import os

    use_studio = (os.environ.get("TIKTOK_USE_STUDIO") or "auto").strip().lower()
    if use_studio == "always":
        from upload_short.tiktok_studio import publish_via_studio

        return publish_via_studio(Path(file_path), caption)
    secrets = require_secrets(("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET"))
    try:
        return TikTokClient(
            http=http,
            client_key=secrets["TIKTOK_CLIENT_KEY"],
            client_secret=secrets["TIKTOK_CLIENT_SECRET"],
            refresh_token=tiktok_refresh_token(),
        ).upload(file_path, caption, cover)
    except UploadError as exc:
        message = str(exc).lower()
        if "invalid_grant" in message or "refresh token" in message:
            from upload_short.tiktok_safari_publish import publish_tiktok_from_safari

            return publish_tiktok_from_safari(Path(file_path), caption)
        if use_studio != "never" and (
            "creator inbox" in message
            or "inbox id" in message
            or "send_to_user_inbox" in message
            or "scope_not_authorized" in message
            or "creator info failed" in message
            or "scope required" in message
            or "401" in message
        ):
            from upload_short.tiktok_studio import publish_via_studio

            return publish_via_studio(Path(file_path), caption)
        raise


def _upload_vk(
    file_path: str | Path,
    caption: Caption,
    cover: str | Path | None,
    http: httpx.Client,
) -> UploadResult:
    try:
        secrets = require_secrets(VK_SECRETS)
        return VkClipsClient(
            http=http,
            access_token=secrets["VK_UPLOAD_TOKEN"],
            group_id=vk_group_id(),
        ).upload(file_path, caption, cover)
    except UploadError as exc:
        message = str(exc).lower()
        if (
            "group auth" in message
            or "group authorization" in message
            or "access_token has expired" in message
            or "user authorization failed" in message
        ):
            from upload_short.vk_bg_upload_clip import upload_vk_clip_from_safari
            import json
            import tempfile

            payload = {
                "title": caption.title,
                "description": caption.description,
                "full_video": caption.full_video,
            }
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False)
                cap_path = handle.name
            try:
                out = upload_vk_clip_from_safari(Path(file_path), Path(cap_path))
                from upload_short.vk_safari_token import sync_vk_upload_token_to_env
                from upload_short.vk_bg_upload_clip import safari_vk_user_token

                sync_vk_upload_token_to_env(safari_vk_user_token())
            finally:
                Path(cap_path).unlink(missing_ok=True)
            return UploadResult(id=str(out["id"]), url=str(out["url"]))
        raise


def _upload_instagram(
    file_path: str | Path,
    caption: Caption,
    cover: str | Path | None,
    http: httpx.Client,
) -> UploadResult:
    try:
        secrets = require_secrets(INSTAGRAM_SECRETS)
        return InstagramReelsClient(
            http=http,
            access_token=secrets["INSTAGRAM_ACCESS_TOKEN"],
            user_id=secrets["INSTAGRAM_USER_ID"],
        ).upload(file_path, caption, cover)
    except UploadError:
        from upload_short.instagram_safari_publish import publish_instagram_reel_from_safari

        return publish_instagram_reel_from_safari(Path(file_path), caption)
