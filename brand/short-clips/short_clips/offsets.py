"""Load curated setlist offsets and accepted song-upload in-points."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class FullShowOffsets:
    """Song starts inside one full-concert recording."""

    source_id: str
    source_url: str
    songs: dict[str, int]


@dataclass(frozen=True)
class SongUploadStart:
    """An accepted manual in-point on a song-scoped upload."""

    source_id: str
    source_url: str
    song: str
    start_sec: int


@dataclass(frozen=True)
class SetlistOffsets:
    """Curated in-points keyed by source and song."""

    version: int
    full_shows: tuple[FullShowOffsets, ...]
    song_uploads: tuple[SongUploadStart, ...]


def source_id_from_url(source_url: str) -> str:
    """Return the trailing VK video id or the last path segment of ``source_url``."""
    tail = source_url.rstrip("/").rsplit("_", 1)[-1]
    return tail.rsplit("/", 1)[-1]


def load_setlist_offsets(path: Path) -> SetlistOffsets:
    """Read ``setlist-offsets.yaml``.

    Args:
        path: Offsets file path.

    Returns:
        The parsed offset tables.

    Raises:
        ValueError: If the file is not a mapping.
        OSError: If ``path`` cannot be read.
    """
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("setlist offsets must be a mapping")
    full_shows = []
    for item in raw.get("full_shows") or ():
        songs = {
            str(song): int(body["start_sec"])
            for song, body in (item.get("songs") or {}).items()
        }
        full_shows.append(
            FullShowOffsets(
                source_id=str(item["source_id"]),
                source_url=str(item["source_url"]),
                songs=songs,
            )
        )
    song_uploads = tuple(
        SongUploadStart(
            source_id=str(item["source_id"]),
            source_url=str(item["source_url"]),
            song=str(item["song"]),
            start_sec=int(item["start_sec"]),
        )
        for item in raw.get("song_uploads") or ()
    )
    return SetlistOffsets(
        version=int(raw["version"]),
        full_shows=tuple(full_shows),
        song_uploads=song_uploads,
    )


def resolve_setlist_offset(offsets: SetlistOffsets, source_url: str, song: str) -> int | None:
    """Return the curated full-show start for ``song`` on ``source_url``.

    Args:
        offsets: Loaded offset tables.
        source_url: Candidate watch URL.
        song: Song title as published.

    Returns:
        Start second, or ``None`` when the table has no row.
    """
    source_id = source_id_from_url(source_url)
    for show in offsets.full_shows:
        if show.source_url == source_url or show.source_id == source_id:
            return show.songs.get(song)
    return None


def resolve_song_upload_start(offsets: SetlistOffsets, source_url: str, song: str) -> int | None:
    """Return the accepted manual start for a song-scoped upload.

    Args:
        offsets: Loaded offset tables.
        source_url: Candidate watch URL.
        song: Song title as published.

    Returns:
        Start second, or ``None`` when the table has no row.
    """
    source_id = source_id_from_url(source_url)
    for row in offsets.song_uploads:
        if row.song != song:
            continue
        if row.source_url == source_url or row.source_id == source_id:
            return row.start_sec
    return None
