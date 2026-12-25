"""Stable id for one vertical clip window on a source URL."""

from __future__ import annotations

import hashlib


def clip_uid(source_url: str, start_sec: int, duration_sec: int) -> str:
    """Return a short hex id for ``source_url`` at ``start_sec`` for ``duration_sec``.

    Args:
        source_url: Canonical VK Video or YouTube URL for the master recording.
        start_sec: In-point in seconds.
        duration_sec: Clip length in seconds.

    Returns:
        Sixteen lowercase hex characters.
    """
    payload = f"{source_url.strip()}|{int(start_sec)}|{int(duration_sec)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]