"""Read clip_uid and related fields from a rendered set directory."""

from __future__ import annotations

import json
from pathlib import Path


def clip_uid_for_file(set_dir: Path, file_name: str) -> str:
    meta_path = set_dir / "clip-meta.json"
    if not meta_path.is_file():
        return ""
    try:
        payload = json.loads(meta_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return ""
    if not isinstance(payload, dict):
        return ""
    row = payload.get(file_name)
    if not isinstance(row, dict):
        return ""
    return str(row.get("clip_uid") or "").strip()