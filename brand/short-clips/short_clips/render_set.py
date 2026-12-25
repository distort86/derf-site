"""Render approved clip rows to vertical MP4 with ffmpeg."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from collections.abc import Callable
from typing import Any, Mapping

import yaml

from short_clips.captions import clip_to_caption_row
from short_clips.seo import build_seo_package
from short_clips.clip_uid import clip_uid
from short_clips.hook_resolve import ffmpeg_exe
from short_clips.policy import SelectionPolicy, load_selection_policy
from short_clips.video_vf import instagram_square_file_name, square_crop_filter, vertical_crop_filter


class RenderError(RuntimeError):
    """Rendering failed or ffmpeg is unavailable."""


def render_clip_set(
    plan_path: Path,
    output_dir: Path,
    *,
    policy_path: Path,
    media_root: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Write ``captions.json``, ``clip-meta.json``, vertical ``out/*.mp4``, and Instagram 1:1 siblings.

    Args:
        plan_path: Clip-set YAML from ``short-clips plan`` with ``approved: true`` rows.
        output_dir: Destination set directory.
        policy_path: Selection policy for crop presets.
        media_root: Directory of downloaded masters keyed by VK video id filename.
        dry_run: When true, only report what would render.

    Returns:
        Render summary JSON.
    """
    policy = load_selection_policy(policy_path)
    plan = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    if not isinstance(plan, dict):
        raise RenderError("plan file must be a mapping")
    clips = [row for row in plan.get("clips") or () if isinstance(row, dict) and row.get("approved")]
    if not clips:
        raise RenderError("no approved clips in plan")

    if not dry_run:
        try:
            ffmpeg_exe()
        except RuntimeError as exc:
            raise RenderError(str(exc)) from exc

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "out").mkdir(parents=True, exist_ok=True)

    caption_rows: list[dict[str, Any]] = []
    meta: dict[str, Any] = {}
    rendered: list[str] = []
    rendered_square: list[str] = []
    missing_sources: list[str] = []
    output_file_corrections: list[dict[str, str]] = []

    for clip in clips:
        file_name, stale = _resolve_output_file_name(clip, len(caption_rows))
        if stale:
            output_file_corrections.append({"was": stale, "now": file_name})
        source_path = _resolve_source_path(clip, media_root)
        if source_path is None:
            missing_sources.append(file_name)
            continue
        uid = clip_uid(
            str(clip.get("source_url") or ""),
            int(clip.get("start_sec") or 0),
            int(clip.get("duration_sec") or policy.duration_sec),
        )
        row = clip_to_caption_row(clip, file_name)
        row["platforms"] = build_seo_package({**clip, "clip_uid": uid})["platforms"]
        caption_rows.append(row)
        meta[file_name] = {
            "clip_uid": uid,
            "song": clip.get("song"),
            "source_url": clip.get("source_url"),
            "start_sec": clip.get("start_sec"),
            "duration_sec": clip.get("duration_sec"),
            "source_path": str(source_path),
        }
        dest = output_dir / "out" / file_name
        square_name = instagram_square_file_name(file_name)
        square_dest = output_dir / "out" / square_name
        if dry_run:
            rendered.append(file_name)
            rendered_square.append(square_name)
            continue
        _ffmpeg_render(
            policy,
            clip,
            source_path=source_path,
            dest=dest,
            vf=vertical_crop_filter,
        )
        rendered.append(file_name)
        _ffmpeg_render(
            policy,
            clip,
            source_path=source_path,
            dest=square_dest,
            vf=square_crop_filter,
        )
        rendered_square.append(square_name)

    if not dry_run and caption_rows:
        (output_dir / "captions.json").write_text(
            json.dumps({"set": plan.get("id") or "set", "clips": caption_rows}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (output_dir / "clip-meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "status": "dry_run" if dry_run else "rendered",
        "set_dir": str(output_dir),
        "rendered": rendered,
        "rendered_square": rendered_square,
        "missing_sources": missing_sources,
        "output_file_corrections": output_file_corrections,
        "captions": len(caption_rows),
    }


def _default_file_name(clip: Mapping[str, Any], index: int) -> str:
    from short_clips.plan import slug_for

    song = str(clip.get("song") or "clip")
    slug = slug_for(song)
    date = str(clip.get("date") or "").strip()
    base = f"{index + 1:02d}-{slug}"
    if date:
        base = f"{base}-{date}"
    return f"{base}.mp4"


def _resolve_output_file_name(clip: Mapping[str, Any], index: int) -> tuple[str, str | None]:
    """Return output basename; rewrite when ``output_file`` slug disagrees with ``song``."""
    from short_clips.plan import slug_for

    song = str(clip.get("song") or "clip")
    slug = slug_for(song)
    raw = str(clip.get("output_file") or "").strip()
    if not raw:
        return _default_file_name(clip, index), None
    stem = Path(raw).stem.lower()
    if slug in stem:
        return raw, None
    return _default_file_name(clip, index), raw


def _probe_video_size(source_path: Path) -> tuple[int | None, int | None]:
    completed = subprocess.run(
        [ffmpeg_exe(), "-hide_banner", "-i", str(source_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    match = re.search(r"Stream #\d+:\d+.* Video:.* (\d+)x(\d+)", completed.stderr)
    if match:
        return int(match.group(1)), int(match.group(2))
    return 1280, 720


def _resolve_source_path(clip: Mapping[str, Any], media_root: Path | None) -> Path | None:
    explicit = clip.get("source_path")
    if explicit:
        path = Path(str(explicit))
        return path if path.is_file() else None
    if media_root is None:
        return None
    source_url = str(clip.get("source_url") or "")
    video_id = source_url.rsplit("_", maxsplit=1)[-1] if "_" in source_url else ""
    if not video_id:
        return None
    for candidate in (media_root / f"{video_id}.mp4", media_root / f"video-211531138_{video_id}.mp4"):
        if candidate.is_file():
            return candidate
    return None


def _ffmpeg_render(
    policy: SelectionPolicy,
    clip: Mapping[str, Any],
    *,
    source_path: Path,
    dest: Path,
    vf: Callable[[str | None, int | None, int | None], str],
) -> None:
    start = int(clip.get("start_sec") or 0)
    duration = int(clip.get("duration_sec") or policy.duration_sec)
    preset_name = str(clip.get("crop_preset") or "") or None
    width, height = _probe_video_size(source_path)
    vf_chain = vf(preset_name, width, height)
    command = [
        ffmpeg_exe(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-ss",
        str(start),
        "-t",
        str(duration),
        "-i",
        str(source_path),
        "-vf",
        vf_chain,
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(dest),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise RenderError(completed.stderr.strip() or "ffmpeg failed")