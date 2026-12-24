"""Rejected preview windows — same master may still be used at another in-point."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Mapping

from short_clips.clip_uid import clip_uid


class RejectedClipsError(ValueError):
    """Rejected-clips file is malformed."""


def load_rejected(path: Path) -> list[dict[str, Any]]:
    """Read ``rejected-clips.jsonl`` rows."""
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise RejectedClipsError(f"{path}:{line_no}: invalid JSON") from exc
        if not isinstance(row, dict):
            raise RejectedClipsError(f"{path}:{line_no}: row must be an object")
        rows.append(row)
    return rows


def rejected_clip_uids(path: Path) -> set[str]:
    """Return clip_uids that failed owner preview on any master."""
    return {str(row.get("clip_uid") or "").strip() for row in load_rejected(path) if row.get("clip_uid")}


def _song_rotation_base(song: str) -> str:
    """Rotation title before venue/concert suffix (``Song - Venue``)."""
    return song.split(" - ", 1)[0].strip()


def song_skipped_for_day(song: str, skipped: set[str]) -> bool:
    """Whether ``song`` is covered by a ``song_rotation_skip`` for today."""
    if song in skipped:
        return True
    base = _song_rotation_base(song)
    if base in skipped:
        return True
    for skip in skipped:
        if _song_rotation_base(skip) == base:
            return True
    return False


def skipped_rotation_songs(path: Path, on: date | None = None) -> set[str]:
    """Songs to skip in ``propose-daily`` / ``preview-daily`` for one calendar day."""
    from datetime import date as date_cls

    day = (on or date_cls.today()).isoformat()
    songs: set[str] = set()
    for row in load_rejected(path):
        if str(row.get("reject_scope") or "") != "song_rotation_skip":
            continue
        if str(row.get("rejected_at") or "") != day:
            continue
        song = str(row.get("song") or "").strip()
        if song:
            songs.add(song)
    return songs


def source_song_pair_rejected(
    pairs: set[tuple[str, str]],
    source_url: str,
    song: str,
) -> bool:
    """Whether ``source_url`` is banned for this song (normalized title)."""
    from short_clips.plan import repeat_song_key

    url = source_url.strip()
    key = repeat_song_key(song)
    for banned_url, banned_song in pairs:
        if banned_url == url and repeat_song_key(banned_song) == key:
            return True
    return False


def rejected_source_song_pairs(path: Path) -> set[tuple[str, str]]:
    """Return (source_url, song) pairs the owner rejected for the whole recording, not one in-point."""
    pairs: set[tuple[str, str]] = set()
    for row in load_rejected(path):
        if str(row.get("reject_scope") or "") != "song_on_source":
            continue
        url = str(row.get("source_url") or "").strip()
        song = str(row.get("song") or "").strip()
        if url and song:
            pairs.add((url, song))
    return pairs


def append_rejected(
    path: Path,
    *,
    source_url: str,
    start_sec: int,
    duration_sec: int,
    song: str,
    note: str,
    on: date | None = None,
) -> dict[str, Any]:
    """Append one rejected window and return the row."""
    row = {
        "clip_uid": clip_uid(source_url, start_sec, duration_sec),
        "source_url": source_url.strip(),
        "start_sec": int(start_sec),
        "duration_sec": int(duration_sec),
        "song": song,
        "rejected_at": (on or date.today()).isoformat(),
        "note": note,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def is_rejected_uid(path: Path, uid: str) -> bool:
    """Return whether ``uid`` is in the rejected list."""
    return uid in rejected_clip_uids(path)


def rejected_starts_for_source(path: Path, source_url: str) -> set[int]:
    """Return rejected in-points on one master (for non-overlapping alternate search)."""
    url = source_url.strip()
    starts: set[int] = set()
    for row in load_rejected(path):
        if str(row.get("source_url") or "").strip() != url:
            continue
        if row.get("start_sec") is None:
            continue
        starts.add(int(row["start_sec"]))
    return starts