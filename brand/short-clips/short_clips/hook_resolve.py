"""Download a master and run energy hook search when setlist offset is missing."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping

from short_clips.clip_uid import clip_uid
from short_clips.energy import read_mono_samples, search_hook_window, window_has_long_silence, window_rms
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
    venv_ytdlp = Path(__file__).resolve().parents[1] / ".venv" / "bin" / "yt-dlp"
    ytdlp = str(venv_ytdlp) if venv_ytdlp.is_file() else (shutil.which("yt-dlp") or "yt-dlp")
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


def _extract_hook_wav(source: Path, media_root: Path, scan_sec: int) -> Path:
    wav = media_root / f"_hook_{source.stem}_{scan_sec}.wav"
    if wav.is_file():
        return wav
    ffmpeg = ffmpeg_exe()
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-t",
            str(scan_sec),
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
        raise RuntimeError("ffmpeg audio extract failed")
    return wav


def find_alternate_hook_start(
    policy: SelectionPolicy,
    clip: Mapping[str, Any],
    media_root: Path,
    rejected_uids: set[str],
    *,
    rejected_starts: set[int] | None = None,
    scan_sec: int = 360,
    step_sec: float = 5.0,
) -> dict[str, Any]:
    """Pick the loudest non-rejected window on the same master within ``scan_sec``.

    Skips windows that overlap any ``rejected_starts`` in-point (same bad take).
    """
    duration = int(clip.get("duration_sec") or policy.duration_sec)
    source_url = str(clip.get("source_url") or "")
    try:
        source = ensure_source(media_root, source_url)
    except RuntimeError as exc:
        return {"error": str(exc)}
    try:
        wav = _extract_hook_wav(source, media_root, scan_sec)
    except RuntimeError as exc:
        return {"error": str(exc)}
    samples, sample_rate = read_mono_samples(wav)
    source_sec = len(samples) / sample_rate
    start_min = policy.avoid_fade.skip_head_sec
    start_max = source_sec - policy.avoid_fade.skip_tail_sec - duration
    if start_max < start_min:
        return {"error": "source_too_short"}
    ranked: list[tuple[int, float]] = []
    cursor = start_min
    while cursor <= start_max:
        start = int(round(cursor))
        if window_has_long_silence(samples, sample_rate, start, duration, policy):
            cursor += step_sec
            continue
        uid = clip_uid(source_url, start, duration)
        if uid in rejected_uids:
            cursor += step_sec
            continue
        if rejected_starts and any(abs(start - other) < duration for other in rejected_starts):
            cursor += step_sec
            continue
        score = window_rms(samples, sample_rate, start, duration)
        ranked.append((start, score))
        cursor += step_sec
    if not ranked:
        return {"error": "no_alternate_window", "needs_decision": True}
    ranked.sort(key=lambda item: (item[1], -item[0]), reverse=True)
    best_start, best_score = ranked[0]
    return {
        "start_sec": best_start,
        "strategy_id": "hook_window_search",
        "score": best_score,
        "alternates": [start for start, _ in ranked[1:4]],
    }