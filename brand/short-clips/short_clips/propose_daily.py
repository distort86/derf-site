"""Pick the single best unpublished short for one calendar day."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import yaml

from short_clips.clip_uid import clip_uid
from short_clips.ledger import load_ledger, published_clip_uids, published_source_songs
from short_clips.offsets import load_setlist_offsets
from short_clips.plan import plan_clip_set
from short_clips.policy import load_selection_policy
from short_clips.catalog import next_rotation_for_publish, resolve_candidates
from short_clips.publish_schedule import build_week_schedule, write_schedule
from short_clips.hook_resolve import resolve_hook_start_sec
from short_clips.seo import build_seo_package

DEFAULT_MEDIA_ROOT = Path("/tmp/derf-media/vk")


def _write_daily_plan(path: Path, on: date, clip: dict[str, Any], status: Any) -> None:
    plan = {
        "id": f"daily-{on.isoformat()}",
        "status": status,
        "duration_sec": clip.get("duration_sec"),
        "clips": [{**clip, "approved": False}],
    }
    path.write_text(yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8")


def propose_daily(
    *,
    policy_path: Path,
    offsets_path: Path,
    sources_path: Path,
    ledger_path: Path,
    schedule_config_path: Path,
    on: date,
) -> dict[str, Any]:
    """Return the best clip that is not already in ``ledger_path``, plus SEO.

    Walks the full ``rotation`` in ``sources.yaml`` (not only the first title).
    """
    policy = load_selection_policy(policy_path)
    offsets = load_setlist_offsets(offsets_path)
    resolved = resolve_candidates(
        sources_path.parent,
        sources_path=sources_path,
        policy_path=policy_path,
        as_of=on,
    )
    ledger = load_ledger(ledger_path)
    schedule_config = yaml.safe_load(schedule_config_path.read_text(encoding="utf-8"))
    if not isinstance(schedule_config, dict):
        raise ValueError("publish-schedule.yaml must be a mapping")

    rotation = next_rotation_for_publish(
        resolved.get("catalog") or {"rotation": resolved["rotation"]},
        ledger_path,
    )
    if not rotation:
        rotation = [str(s) for s in resolved.get("rotation") or ()]
    candidates = [dict(row) for row in resolved.get("candidates") or ()]
    published_history = [] + [
        {"song": row.get("song"), "date": (row.get("published_at") or "")[:10]}
        for row in ledger
        if row.get("song")
    ]
    known_uids = published_clip_uids(ledger)
    tiktok_source_songs = published_source_songs(ledger, platform="tiktok")
    set_dir_template = str(schedule_config.get("set_dir_template") or "/tmp/derf-short-clips/{week_id}/{anchor}")
    week_id = on.isoformat()

    skipped: list[dict[str, str]] = []
    needs_decision = False
    chosen: dict[str, Any] | None = None

    for song in rotation:
        request = {
            "id": f"daily-{on.isoformat()}-{song}",
            "as_of": on.isoformat(),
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
            hook = resolve_hook_start_sec(policy, clip, DEFAULT_MEDIA_ROOT)
            if hook.get("start_sec") is not None:
                clip["start_sec"] = int(hook["start_sec"])
                clip["strategy_id"] = hook.get("strategy_id", "hook_window_search")
                clip["needs_decision"] = False
                clip["decision_reason"] = ""
            else:
                needs_decision = True
                skipped.append(
                    {
                        "song": song,
                        "reason": str(hook.get("error") or clip.get("decision_reason") or "needs decision"),
                    }
                )
                continue
        duration = int(clip.get("duration_sec") or policy.duration_sec)
        uid = clip_uid(str(clip["source_url"]), int(clip["start_sec"]), duration)
        source_url = str(clip.get("source_url") or "")
        if (source_url, song) in tiktok_source_songs:
            skipped.append(
                {"song": song, "reason": "same VK source and song already on TikTok (use another concert or song)"}
            )
            continue
        if uid in known_uids:
            skipped.append({"song": song, "reason": f"clip_uid {uid} already published"})
            continue
        from short_clips.plan import slug_for

        clip["clip_uid"] = uid
        clip["output_file"] = f"01-{slug_for(song)}.mp4"
        clip["set_dir"] = set_dir_template.format(week_id=week_id, anchor=on.isoformat(), day=0)
        chosen = clip
        break

    if chosen is None:
        status = "NEEDS_DECISION" if needs_decision else "empty"
        return {
            "status": status,
            "date": on.isoformat(),
            "skipped": skipped,
            "clip": None,
            "seo": None,
        }

    schedule = build_week_schedule(
        schedule_config,
        week_start=on,
        days=1,
        daily_clips=[chosen],
    )
    schedule_parent = schedule_config_path.parent
    write_schedule(schedule_parent / "schedule.daily.yaml", schedule)
    write_schedule(schedule_parent / "schedule.generated.yaml", schedule)

    seo = build_seo_package(chosen)
    status = "ready"
    if needs_decision and chosen is None:
        status = "NEEDS_DECISION"
    elif chosen and chosen.get("needs_decision"):
        status = "NEEDS_DECISION"
    _write_daily_plan(schedule_config_path.parent / "daily-plan.yaml", on, chosen, status)
    catalog_meta = None
    cat = resolved.get("catalog")
    if cat:
        catalog_meta = {
            "synced_at": cat.get("synced_at"),
            "candidate_count": cat.get("candidate_count"),
            "rotation_head": (resolved.get("rotation") or [])[:5],
        }
    return {
        "status": status,
        "date": on.isoformat(),
        "clip": chosen,
        "seo": seo,
        "skipped": skipped,
        "task_count": len(schedule.get("tasks") or ()),
        "catalog": catalog_meta,
    }