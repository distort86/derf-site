"""Download a master and run energy hook search when setlist offset is missing."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping

from short_clips.energy import search_hook_window
from short_clips.policy import SelectionPolicy

def ensure_source(media_root: Path, source_url: str) -> Path:
    """Download VK/YouTube master into ``media_root`` when missing."""
    import shutil

    video_id = source_url.rsplit("_", maxsplit=1)[-1]
    if "watch?v=" in source_url:
        video_id = source_url.split("watch?v=")[-1].split("&")[0]
    dest = media_root / f"{video_id}.mp4"
    if dest.is_file():
        return dest
    media_root.mkdir(parents=True, exist_ok=True)
    ytdlp = shutil.which("yt-dlp") or "yt-dlp"
    import subprocess

    cmd = [
        ytdlp,
        "--no-playlist",
        "-f",
        "bv*[height<=1080]+ba/b",
        "--merge-output-format",
        "mp4",
        "-o",
        str(dest),
        source_url,
    ]
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if completed.returncode != 0 or not dest.is_file():
        raise RuntimeError(completed.stderr.strip() or "yt-dlp failed")
    return dest


def ffmpeg_exe() -> str:
    env = os.environ.get("FFMPEG")
    if env and Path(env).is_file():
        return env
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def resolve_hook_start_sec(
    policy: SelectionPolicy,
    clip: Mapping[str, Any],
    media_root: Path,
    *,
    search_span_sec: int | None = None,
) -> dict[str, Any]:
    """Return ``{start_sec, strategy_id}`` or ``{error}``."""
    duration = int(clip.get("duration_sec") or policy.duration_sec)
    try:
        source = ensure_source(media_root, str(clip["source_url"]))
    except RuntimeError as exc:
        return {"error": str(exc)}
    span = int(search_span_sec or policy.hook_window_search.search_span_sec)
    wav = media_root / f"_hook_{source.stem}.wav"
    ffmpeg = ffmpeg_exe()
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-t",
            str(span),
            "-i",
            str(source),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "44100",
            "-sample_fmt",
            "s16",
            str(wav),
        ],
        check=False,
    )
    if not wav.is_file():
        return {"error": "ffmpeg audio extract failed"}
    window = search_hook_window(wav, policy, duration)
    if window.needs_decision:
        return {"error": window.reason or "flat energy", "needs_decision": True}
    return {
        "start_sec": window.start_sec,
        "strategy_id": "hook_window_search",
        "score": window.score,
    }