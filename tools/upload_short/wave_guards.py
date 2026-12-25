"""Guards so one anchor short does not create duplicate platform posts."""

from __future__ import annotations

import json
from pathlib import Path

from upload_short.errors import UploadError

_REPO = Path(__file__).resolve().parents[2]
LEDGER = _REPO / "brand" / "short-clips" / "ledger.jsonl"


def require_single_youtube_upload(*, clip_uid: str) -> None:
    """Refuse a second YouTube API publish for the same ``clip_uid``.

    The daily wave must call ``upload-short --platform youtube`` exactly once per anchor.
    Do not also upload the same MP4 via YouTube Studio as a regular long-form «Видео».

    Args:
        clip_uid: Stable id for this clip window.

    Raises:
        UploadError: A YouTube row already exists for this anchor.
    """
    uid = (clip_uid or "").strip()
    if not uid or not LEDGER.is_file():
        return
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict):
            continue
        if str(row.get("platform") or "").lower() != "youtube":
            continue
        if str(row.get("clip_uid") or "") == uid:
            raise UploadError(
                f"YouTube already has clip_uid {uid} ({row.get('url')}). "
                "One Short per wave — do not upload again in Studio as a regular video."
            )