"""Read a rendered short-clip set from captions.json and out/*.mp4."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REQUIRED_CLIP_FIELDS = ("file", "title", "description", "full_video")


class ClipSetError(ValueError):
    """The clip-set directory is missing or does not match the captions schema."""


def list_pending(set_dir: Path | str) -> dict[str, Any]:
    """Return clips whose MP4 is present, plus names whose file is missing.

    Args:
        set_dir: Directory that holds ``captions.json`` and ``out/*.mp4``.

    Returns:
        The set id, pending clip rows, and any captioned files that are absent.

    Raises:
        ClipSetError: ``captions.json`` is missing or a clip row is incomplete.
    """
    root = Path(set_dir)
    captions_path = root / "captions.json"
    if not captions_path.is_file():
        raise ClipSetError(f"captions.json is missing in {root}")
    try:
        payload = json.loads(captions_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ClipSetError("captions.json is not valid JSON") from exc
    clips = payload.get("clips")
    if not isinstance(clips, list):
        raise ClipSetError("captions.json must contain a clips list")
    pending: list[dict[str, str]] = []
    missing: list[str] = []
    for index, row in enumerate(clips):
        clip = _clip_row(row, index)
        video_path = root / "out" / clip["file"]
        if not video_path.is_file():
            missing.append(clip["file"])
            continue
        pending.append({**clip, "path": str(video_path)})
    return {"set": str(payload.get("set") or ""), "clips": pending, "missing": missing}


def clip_by_file(set_dir: Path | str, file_name: str) -> dict[str, str]:
    """Return one pending clip row named ``file_name``.

    Args:
        set_dir: Directory that holds the clip set.
        file_name: MP4 basename listed in ``captions.json``.

    Returns:
        The pending clip row, including its filesystem path.

    Raises:
        ClipSetError: The file is not a pending clip in this set.
    """
    pending = list_pending(set_dir)
    for clip in pending["clips"]:
        if clip["file"] == file_name:
            return clip
    if file_name in pending["missing"]:
        raise ClipSetError(f"{file_name} is listed in captions.json but out/{file_name} is missing")
    raise ClipSetError(f"{file_name} is not in captions.json")


def _clip_row(row: Any, index: int) -> dict[str, str]:
    if not isinstance(row, dict):
        raise ClipSetError(f"clips[{index}] must be an object")
    missing = [field for field in REQUIRED_CLIP_FIELDS if not str(row.get(field) or "").strip()]
    if missing:
        raise ClipSetError(f"clips[{index}] is missing {', '.join(missing)}")
    clip = {field: str(row[field]).strip() for field in REQUIRED_CLIP_FIELDS}
    file_name = clip["file"]
    if Path(file_name).name != file_name or file_name in {".", ".."}:
        raise ClipSetError(f"clips[{index}] file must be a basename")
    song = str(row.get("song") or "").strip()
    if song:
        clip["song"] = song
    platforms = row.get("platforms")
    if isinstance(platforms, dict):
        clip["platforms"] = platforms
    return clip
