"""Download (if needed), find hook, and render playable preview MP4s."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

from short_clips.clip_uid import clip_uid
from short_clips.ledger import load_ledger, published_clip_uids, published_source_songs
from short_clips.offsets import load_setlist_offsets, resolve_song_upload_start
from short_clips.plan import plan_clip_set, slug_for
from short_clips.policy import load_selection_policy
from short_clips.catalog import next_rotation_for_publish, resolve_candidates
from short_clips.hook_resolve import ensure_source
from short_clips.seo import build_seo_package
from short_clips.video_vf import vertical_crop_filter


def ffmpeg_exe() -> str:
    env = os.environ.get("FFMPEG")
    if env and Path(env).is_file():
        return env
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise RuntimeError("install imageio-ffmpeg or set FFMPEG") from exc


def render_previews(
    source: Path,
    start_sec: int,
    duration_sec: int,
    output_dir: Path,
    slug: str,
    *,
    crop_preset: str | None = None,
    width: int | None = None,
    height: int | None = None,
) -> dict[str, str]:
    ffmpeg = ffmpeg_exe()
    output_dir.mkdir(parents=True, exist_ok=True)
    listen = output_dir / f"derf-daily-{slug}-{start_sec}s-{duration_sec}s-listen.mp4"
    vertical = output_dir / f"derf-daily-{slug}-{start_sec}s-{duration_sec}s-vertical.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            str(start_sec),
            "-t",
            str(duration_sec),
            "-i",
            str(source),
            "-vf",
            "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "22",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(listen),
        ],
        check=True,
    )
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            str(start_sec),
            "-t",
            str(duration_sec),
            "-i",
            str(source),
            "-vf",
            vertical_crop_filter(crop_preset, width, height),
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
            str(vertical),
        ],
        check=True,
    )
    return {"listen_mp4": str(listen), "vertical_mp4": str(vertical)}


def extract_preview_frames(
    vertical: Path,
    output_dir: Path,
    slug: str,
    duration_sec: int,
) -> list[str]:
    """Write start/mid JPG stills next to preview MP4s (paths that actually exist)."""
    frames_dir = output_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    start = frames_dir / f"{slug}-start.jpg"
    mid = frames_dir / f"{slug}-mid.jpg"
    mid_sec = max(1, duration_sec // 2)
    ffmpeg = ffmpeg_exe()
    for dest, ss in ((start, 0), (mid, mid_sec)):
        subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                str(ss),
                "-i",
                str(vertical),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(dest),
            ],
            check=True,
        )
    return [str(start), str(mid)]


def _publish_workspace_preview(vertical: Path, package_root: Path) -> str:
    """Copy the vertical MP4 into the repo so Glass can open it (agent store paths often 404)."""
    dest_dir = package_root / ".preview"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "daily-vertical.mp4"
    shutil.copy2(vertical, dest)
    return str(dest)


def preview_daily(
    *,
    package_root: Path,
    media_root: Path,
    output_dir: Path,
    on: date,
) -> dict[str, Any]:
    """Pick first unpublished clip, render previews, return paths and SEO."""
    policy = load_selection_policy(package_root / "selection-policy.yaml")
    offsets = load_setlist_offsets(package_root / "setlist-offsets.yaml")
    resolved = resolve_candidates(package_root, as_of=on)
    ledger = load_ledger(package_root / "ledger.jsonl")
    from short_clips.hook_resolve import find_alternate_hook_start
    from short_clips.propose_daily import (
        FALLBACK_AFTER_REJECTS_ON_MASTER,
        _full_show_blocks_hook,
        _try_fallback_master,
    )
    from short_clips.rejected import (
        rejected_clip_uids,
        rejected_source_song_pairs,
        source_song_pair_rejected,
        rejected_starts_for_source,
        skipped_rotation_songs,
        song_skipped_for_day,
    )

    rejected_path = package_root / "rejected-clips.jsonl"
    known = published_clip_uids(ledger) | rejected_clip_uids(rejected_path)
    rejected_takes = rejected_source_song_pairs(rejected_path)
    skip_songs_today = skipped_rotation_songs(rejected_path, on)
    tiktok_pairs = published_source_songs(ledger, platform="tiktok")
    rotation = next_rotation_for_publish(
        resolved.get("catalog") or {"rotation": resolved["rotation"]},
        package_root / "ledger.jsonl",
    ) or [str(s) for s in resolved.get("rotation") or ()]
    candidates = [dict(row) for row in resolved.get("candidates") or ()]
    candidates_by_url = {
        str(row.get("source_url") or ""): row for row in candidates if row.get("source_url")
    }
    published_history = [
        {"song": row.get("song"), "date": (row.get("published_at") or "")[:10]}
        for row in ledger
        if row.get("song")
    ]

    for song in rotation:
        if song_skipped_for_day(song, skip_songs_today):
            continue
        request = {
            "as_of": on.isoformat(),
            "songs": [song],
            "candidates": candidates,
            "published": published_history,
            "duration_sec": policy.duration_sec,
        }
        plan = plan_clip_set(policy, offsets, request)
        rows = [r for r in plan.get("clips") or () if isinstance(r, dict)]
        if not rows or rows[0].get("skipped"):
            continue
        clip = rows[0]
        if clip.get("needs_decision") or clip.get("start_sec") is None:
            from short_clips.hook_resolve import resolve_hook_start_sec

            hook_url = str(clip.get("source_url") or "")
            if _full_show_blocks_hook(policy, offsets, candidates_by_url, hook_url, song):
                continue
            hook = resolve_hook_start_sec(policy, clip, media_root)
            if hook.get("start_sec") is None:
                continue
            clip["start_sec"] = int(hook["start_sec"])
            clip["needs_decision"] = False
        source_url = str(clip["source_url"] or "")
        song_name = str(clip.get("song") or song)
        if (source_url, song_name) in tiktok_pairs:
            continue
        duration = int(clip["duration_sec"])
        if source_song_pair_rejected(rejected_takes, source_url, song_name):
            fb_only = _try_fallback_master(
                policy,
                offsets,
                candidates_by_url,
                clip,
                duration=duration,
                media_root=media_root,
                known_uids=known,
                rejected_path=rejected_path,
            )
            if fb_only is None:
                continue
            clip = fb_only
            source_url = str(clip["source_url"])
        uid = clip_uid(source_url, int(clip["start_sec"]), duration)
        rejected_on_master = rejected_starts_for_source(rejected_path, source_url)
        if uid in known:
            if len(rejected_on_master) >= FALLBACK_AFTER_REJECTS_ON_MASTER:
                fb = _try_fallback_master(
                    policy,
                    offsets,
                    candidates_by_url,
                    clip,
                    duration=duration,
                    media_root=media_root,
                    known_uids=known,
                    rejected_path=rejected_path,
                )
                if fb is not None:
                    clip = fb
                    source_url = str(clip["source_url"])
                    uid = str(clip["clip_uid"])
                else:
                    continue
            else:
                alt = find_alternate_hook_start(
                    policy,
                    clip,
                    media_root,
                    known,
                    rejected_starts=rejected_on_master,
                )
                if alt.get("start_sec") is None:
                    fb = _try_fallback_master(
                        policy,
                        offsets,
                        candidates_by_url,
                        clip,
                        duration=duration,
                        media_root=media_root,
                        known_uids=known,
                        rejected_path=rejected_path,
                    )
                    if fb is None:
                        continue
                    clip = fb
                    uid = str(clip["clip_uid"])
                else:
                    clip["start_sec"] = int(alt["start_sec"])
                    clip["strategy_id"] = alt.get("strategy_id", "hook_window_search")
                    uid = clip_uid(source_url, int(clip["start_sec"]), duration)
        if uid in known:
            continue
        source = ensure_source(media_root, str(clip["source_url"]))
        slug = slug_for(song)
        preset_name = str(clip.get("crop_preset") or "")
        crop_preset = None
        if preset_name:
            for preset in policy.crop_presets:
                if preset.preset_id == preset_name:
                    crop_preset = preset.crop
                    break
        paths = render_previews(
            source,
            int(clip["start_sec"]),
            duration,
            output_dir,
            slug,
            crop_preset=crop_preset,
            width=int(clip["width"]) if clip.get("width") else 1280,
            height=int(clip["height"]) if clip.get("height") else 720,
        )
        vertical = Path(paths["vertical_mp4"])
        clip["preview_frame_paths"] = extract_preview_frames(vertical, output_dir, slug, duration)
        workspace_vertical = _publish_workspace_preview(vertical, package_root)
        clip["clip_uid"] = uid
        seo = build_seo_package(clip)
        return {
            "status": "ready",
            "date": on.isoformat(),
            "clip": clip,
            "seo": seo,
            "previews": paths,
            "primary_preview": workspace_vertical,
            "workspace_preview": workspace_vertical,
        }
    return {"status": "empty", "date": on.isoformat()}


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--media-root", type=Path, default=Path("/tmp/derf-media/vk"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = preview_daily(
        package_root=root,
        media_root=args.media_root,
        output_dir=args.output_dir,
        on=date.fromisoformat(args.date),
    )
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 0 if result.get("status") == "ready" else 2


if __name__ == "__main__":
    raise SystemExit(main())