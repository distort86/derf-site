"""Append-only publication ledger for clip windows and platforms."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping


class LedgerError(ValueError):
    """The ledger file is missing or malformed."""


def load_ledger(path: Path) -> list[dict[str, Any]]:
    """Read every JSON line from ``path``.

    Args:
        path: Path to ``ledger.jsonl``.

    Returns:
        Parsed rows. An empty file yields an empty list.

    Raises:
        LedgerError: A line is not a JSON object.
    """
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
            raise LedgerError(f"{path}:{line_no}: invalid JSON") from exc
        if not isinstance(row, dict):
            raise LedgerError(f"{path}:{line_no}: row must be an object")
        rows.append(row)
    return rows


def save_ledger(path: Path, rows: Iterable[Mapping[str, Any]]) -> None:
    """Rewrite ``path`` from ``rows``.

    Args:
        path: Destination ``ledger.jsonl``.
        rows: Publication rows to persist.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(dict(row), ensure_ascii=False) + "\n" for row in rows)
    path.write_text(text, encoding="utf-8")


def append_ledger(path: Path, row: Mapping[str, Any]) -> None:
    """Append one publication row."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(dict(row), ensure_ascii=False) + "\n")


def published_source_songs(
    rows: Iterable[Mapping[str, Any]],
    *,
    platform: str | None = None,
) -> set[tuple[str, str]]:
    """Return (source_url, song) pairs already published."""
    keys: set[tuple[str, str]] = set()
    for row in rows:
        if platform is not None and str(row.get("platform") or "").strip().lower() != platform:
            continue
        source = str(row.get("source_url") or "").strip()
        song = str(row.get("song") or "").strip()
        if source and song:
            keys.add((source, song))
    return keys


def published_clip_uids(
    rows: Iterable[Mapping[str, Any]],
    *,
    platform: str | None = None,
) -> set[str]:
    """Return clip_uids that already went to ``platform`` (or any platform)."""
    uids: set[str] = set()
    for row in rows:
        uid = str(row.get("clip_uid") or "").strip()
        if not uid:
            continue
        if platform is None or str(row.get("platform") or "").strip().lower() == platform:
            uids.add(uid)
    return uids


def published_songs(
    rows: Iterable[Mapping[str, Any]],
    *,
    platform: str | None = None,
) -> set[str]:
    """Return song titles that already have a ledger row."""
    songs: set[str] = set()
    for row in rows:
        if platform is not None and str(row.get("platform") or "").strip().lower() != platform:
            continue
        song = str(row.get("song") or "").strip()
        if song:
            songs.add(song)
    return songs


def ledger_rows_for_publish_log(
    set_dir: Path,
    publish_log_name: str = "publish-log.jsonl",
) -> list[dict[str, Any]]:
    """Map ``publish-log.jsonl`` lines into ledger rows when ``clip_uid`` is known.

    Args:
        set_dir: Rendered clip-set directory.
        publish_log_name: Basename of the per-set publish log.

    Returns:
        Rows ready to append to the global ledger. Rows without ``clip_uid`` are skipped.
    """
    log_path = set_dir / publish_log_name
    meta_path = set_dir / "clip-meta.json"
    meta: dict[str, Any] = {}
    if meta_path.is_file():
        try:
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                meta = loaded
        except json.JSONDecodeError:
            meta = {}
    if not log_path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for raw in log_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict):
            continue
        file_name = str(row.get("file") or "")
        clip_meta = dict(meta.get(file_name) or {})
        clip_uid = str(clip_meta.get("clip_uid") or row.get("clip_uid") or "").strip()
        if not clip_uid:
            continue
        out.append(
            {
                "clip_uid": clip_uid,
                "song": clip_meta.get("song") or "",
                "platform": row.get("platform"),
                "id": row.get("id") or "",
                "url": row.get("url") or "",
                "published_at": row.get("logged_at") or row.get("published_at") or "",
                "source_url": clip_meta.get("source_url") or "",
                "start_sec": clip_meta.get("start_sec"),
                "duration_sec": clip_meta.get("duration_sec"),
                "set_dir": str(set_dir),
            }
        )
    return out


def merge_ledger(
    ledger_rows: Iterable[Mapping[str, Any]],
    incoming: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Return ``ledger_rows`` plus ``incoming`` rows that are not duplicates.

    Duplicate means the same ``clip_uid``, ``platform``, and ``url``.
    """
    seen: set[tuple[str, str, str]] = set()
    merged: list[dict[str, Any]] = []
    for row in ledger_rows:
        merged.append(dict(row))
        seen.add(_ledger_key(row))
    for row in incoming:
        key = _ledger_key(row)
        if key in seen:
            continue
        seen.add(key)
        merged.append(dict(row))
    return merged


def _ledger_key(row: Mapping[str, Any]) -> tuple[str, str, str]:
    return (
        str(row.get("clip_uid") or ""),
        str(row.get("platform") or "").lower(),
        str(row.get("url") or ""),
    )