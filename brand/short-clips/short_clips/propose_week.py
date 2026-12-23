"""Propose one week of anchor clips and a wave publish schedule."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Mapping

import yaml

from short_clips.clip_uid import clip_uid
from short_clips.ledger import load_ledger, published_clip_uids
from short_clips.offsets import load_setlist_offsets
from short_clips.plan import plan_clip_set, slug_for
from short_clips.policy import load_selection_policy
from short_clips.catalog import next_rotation_for_publish, resolve_candidates
from short_clips.publish_schedule import build_week_schedule, write_schedule


def propose_week(
    *,
    policy_path: Path,
    offsets_path: Path,
    sources_path: Path,
    ledger_path: Path,
    schedule_config_path: Path,
    output_schedule_path: Path,
    week_start: date,
    days: int = 7,
) -> dict[str, Any]:
    """Plan up to ``days`` unpublished clips and write the wave schedule.

    Returns:
        Summary with ``status``, planned clips, and schedule path.
    """
    policy = load_selection_policy(policy_path)
    offsets = load_setlist_offsets(offsets_path)
    resolved = resolve_candidates(
        sources_path.parent,
        sources_path=sources_path,
        policy_path=policy_path,
        as_of=week_start,
    )
    ledger = load_ledger(ledger_path)
    schedule_config = yaml.safe_load(schedule_config_path.read_text(encoding="utf-8"))
    if not isinstance(schedule_config, dict):
        raise ValueError("publish-schedule.yaml must be a mapping")

    rotation = next_rotation_for_publish(
        resolved.get("catalog") or {"rotation": resolved["rotation"]},
        ledger_path,
    ) or [str(s) for s in resolved.get("rotation") or ()]
    candidates = [dict(row) for row in resolved.get("candidates") or ()]
    published_history = [] + [
        {"song": row.get("song"), "date": (row.get("published_at") or "")[:10]}
        for row in ledger
        if row.get("song")
    ]
    set_dir_template = str(schedule_config.get("set_dir_template") or "/tmp/derf-short-clips/{week_id}/{anchor}")
    week_id = f"{week_start.isoformat()}"
    tiktok_uids = published_clip_uids(ledger, platform="tiktok")
    all_uids = published_clip_uids(ledger)

    daily_clips: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    needs_decision = False

    for day_offset in range(days):
        song = _pick_next_song(rotation, day_offset, daily_clips, skipped)
        if song is None:
            break
        request = {
            "id": f"{week_id}-d{day_offset}",
            "as_of": week_start.isoformat(),
            "songs": [song],
            "candidates": candidates,
            "published": published_history,
            "duration_sec": policy.duration_sec,
        }
        plan = plan_clip_set(policy, offsets, request)
        if plan.get("status") == "NEEDS_DECISION":
            needs_decision = True
        clip_rows = [row for row in plan.get("clips") or () if isinstance(row, dict)]
        if not clip_rows:
            skipped.append({"song": song, "reason": "empty plan"})
            continue
        clip = clip_rows[0]
        if clip.get("skipped"):
            skipped.append({"song": song, "reason": str(clip.get("decision_reason") or "skipped")})
            continue
        if clip.get("needs_decision") or clip.get("start_sec") is None:
            needs_decision = True
            skipped.append({"song": song, "reason": str(clip.get("decision_reason") or "needs decision")})
            continue
        duration = int(clip.get("duration_sec") or policy.duration_sec)
        uid = clip_uid(str(clip["source_url"]), int(clip["start_sec"]), duration)
        if uid in tiktok_uids or uid in all_uids:
            skipped.append({"song": song, "reason": f"clip_uid {uid} already published"})
            continue
        slug = slug_for(song)
        anchor = (week_start.isoformat() if day_offset == 0 else (week_start.isoformat()))
        clip["clip_uid"] = uid
        clip["output_file"] = f"{len(daily_clips) + 1:02d}-{slug}.mp4"
        clip["set_dir"] = set_dir_template.format(week_id=week_id, anchor=week_start.isoformat(), day=day_offset)
        daily_clips.append(clip)

    schedule = build_week_schedule(
        schedule_config,
        week_start=week_start,
        days=days,
        daily_clips=daily_clips,
    )
    write_schedule(output_schedule_path, schedule)

    status = "ready"
    if needs_decision:
        status = "NEEDS_DECISION"
    if not daily_clips:
        status = "NEEDS_DECISION" if needs_decision else "empty"

    return {
        "status": status,
        "week_start": week_start.isoformat(),
        "clips": daily_clips,
        "skipped": skipped,
        "schedule_path": str(output_schedule_path),
        "task_count": len(schedule.get("tasks") or ()),
    }


def _pick_next_song(
    rotation: list[str],
    day_offset: int,
    planned: list[Mapping[str, Any]],
    skipped: list[Mapping[str, str]],
) -> str | None:
    if not rotation:
        return None
    used = {str(row.get("song")) for row in planned} | {row["song"] for row in skipped if row.get("song")}
    for index in range(len(rotation)):
        song = rotation[(day_offset + index) % len(rotation)]
        if song not in used:
            return song
    return None