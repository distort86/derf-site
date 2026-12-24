"""Wave publishing schedule: one anchor short per day, all platforms same calendar day."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any, Mapping

import yaml

from short_clips.clip_uid import clip_uid


class ScheduleError(ValueError):
    """Schedule YAML is invalid."""


def load_publish_schedule(path: Path) -> dict[str, Any]:
    """Read ``publish-schedule.yaml``."""
    if not path.is_file():
        raise ScheduleError(f"missing schedule config: {path}")
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ScheduleError("publish schedule must be a mapping")
    return payload


def wave_offsets(schedule_config: Mapping[str, Any]) -> dict[str, int]:
    """Return platform name to day offset from the anchor publish day."""
    wave = schedule_config.get("wave")
    if not isinstance(wave, dict):
        raise ScheduleError("publish schedule must define wave offsets")
    return {str(name).lower(): int(offset) for name, offset in wave.items()}


def build_week_schedule(
    schedule_config: Mapping[str, Any],
    *,
    week_start: date,
    days: int,
    daily_clips: list[dict[str, Any]],
) -> dict[str, Any]:
    """Expand ``daily_clips`` into per-day platform tasks.

    Args:
        schedule_config: Loaded ``publish-schedule.yaml``.
        week_start: Calendar date for day 0 (TikTok anchor for the first clip).
        days: Number of anchor days to fill (usually 7).
        daily_clips: One planned clip dict per anchor day, in order.

    Returns:
        A schedule document with ``tasks`` sorted by date.
    """
    offsets = wave_offsets(schedule_config)
    primary = str(schedule_config.get("primary_platform") or "tiktok").lower()
    if primary not in offsets:
        raise ScheduleError(f"primary_platform {primary} is missing from wave")
    tasks: list[dict[str, Any]] = []
    for day_index in range(days):
        if day_index >= len(daily_clips):
            break
        clip = daily_clips[day_index]
        if clip.get("skipped") or clip.get("needs_decision"):
            continue
        start_sec = clip.get("start_sec")
        duration = int(clip.get("duration_sec") or schedule_config.get("duration_sec") or 35)
        source_url = str(clip.get("source_url") or "")
        if start_sec is None or not source_url:
            continue
        uid = clip_uid(source_url, int(start_sec), duration)
        anchor = week_start + timedelta(days=day_index)
        for platform, offset in sorted(offsets.items(), key=lambda item: item[1]):
            publish_on = anchor + timedelta(days=offset)
            tasks.append(
                {
                    "date": publish_on.isoformat(),
                    "platform": platform,
                    "clip_uid": uid,
                    "song": clip.get("song"),
                    "file": clip.get("output_file"),
                    "set_dir": clip.get("set_dir"),
                    "anchor_date": anchor.isoformat(),
                    "primary": platform == primary,
                }
            )
    return {
        "version": int(schedule_config.get("version") or 1),
        "week_start": week_start.isoformat(),
        "primary_platform": primary,
        "wave": offsets,
        "tasks": tasks,
    }


def tasks_for_date(schedule: Mapping[str, Any], on: date) -> list[dict[str, Any]]:
    """Return tasks whose ``date`` equals ``on``."""
    key = on.isoformat()
    return [dict(task) for task in schedule.get("tasks") or () if str(task.get("date")) == key]


def write_schedule(path: Path, schedule: Mapping[str, Any]) -> None:
    """Persist a schedule YAML file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(dict(schedule), sort_keys=False, allow_unicode=True), encoding="utf-8")


def resolve_schedule_path(package_root: Path, on: date) -> Path:
    """Pick a schedule file that has tasks for ``on``.

    ``propose-daily`` writes ``schedule.daily.yaml``; ``propose-week`` writes
    ``schedule.generated.yaml``. Without this helper, ``publish-today`` could
    read an empty generated file and look like a dead link in automation.
    """
    candidates = (
        package_root / "schedule.daily.yaml",
        package_root / "schedule.generated.yaml",
    )
    for path in candidates:
        if not path.is_file():
            continue
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and tasks_for_date(payload, on):
            return path
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]