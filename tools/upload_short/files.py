"""Local clip and cover files accepted by the upload clients."""

from __future__ import annotations

from pathlib import Path

from upload_short.errors import UploadError

VIDEO_SUFFIXES = frozenset({".mp4"})
COVER_SUFFIXES = frozenset({".jpg", ".jpeg", ".png"})


def require_video_file(path: str | Path) -> Path:
    """Return an existing MP4 path.

    Args:
        path: Local video file.

    Returns:
        The resolved path.

    Raises:
        UploadError: The file is missing or is not an MP4.
    """
    video = Path(path)
    if not video.is_file():
        raise UploadError(f"video file is missing: {path}")
    if video.suffix.lower() not in VIDEO_SUFFIXES:
        raise UploadError("video file must be an MP4")
    return video


def require_cover_file(path: str | Path) -> Path:
    """Return an existing JPEG or PNG cover path.

    Args:
        path: Local cover image.

    Returns:
        The resolved path.

    Raises:
        UploadError: The file is missing or is not a JPEG or PNG.
    """
    cover = Path(path)
    if not cover.is_file():
        raise UploadError(f"cover file is missing: {path}")
    if cover.suffix.lower() not in COVER_SUFFIXES:
        raise UploadError("cover file must be a JPEG or PNG")
    return cover


def is_public_url(value: str) -> bool:
    """Return whether ``value`` is an HTTP or HTTPS URL."""
    return value.startswith("https://") or value.startswith("http://")
