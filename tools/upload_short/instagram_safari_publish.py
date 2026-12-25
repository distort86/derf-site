"""Publish an Instagram Reel using Safari sessionid (instagrapi), no Graph token."""

from __future__ import annotations

import subprocess
from pathlib import Path

from upload_short.caption import Caption
from upload_short.errors import UploadError
from upload_short.result import UploadResult
from upload_short.safari_cookies import safari_sessionid


def _ffmpeg_thumbnail(video: Path) -> Path:
    thumb = video.with_suffix(video.suffix + ".upload-thumb.jpg")
    try:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise UploadError("imageio-ffmpeg required for Instagram Safari upload thumbnails") from exc
    proc = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            "1",
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(thumb),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not thumb.is_file():
        raise UploadError(proc.stderr or "ffmpeg thumbnail failed")
    return thumb


def publish_instagram_reel_from_safari(file_path: Path, caption: Caption) -> UploadResult:
    """Upload square or vertical MP4 as Reel on the Safari-logged-in account."""
    try:
        from instagrapi import Client
    except ImportError as exc:
        raise UploadError("install instagrapi in brand/short-clips/.venv") from exc

    video = Path(file_path).expanduser().resolve()
    if not video.is_file():
        raise UploadError(f"video not found: {video}")
    body = caption.social_caption.strip()
    if not body:
        raise UploadError("empty Instagram caption")

    sessionid = safari_sessionid("instagram.com")
    client = Client()
    client.login_by_sessionid(sessionid)
    thumb = _ffmpeg_thumbnail(video)
    media = client.clip_upload(video, body, thumbnail=thumb)
    code = str(media.code or "")
    media_id = str(media.pk or media.id or "")
    url = f"https://www.instagram.com/reel/{code}/" if code else ""
    if not url:
        raise UploadError("Instagram clip_upload returned no permalink")
    return UploadResult(id=media_id or code, url=url)