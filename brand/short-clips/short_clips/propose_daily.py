"""Pick the single best unpublished short for one calendar day."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Mapping

import yaml

from short_clips.clip_uid import clip_uid
from short_clips.ledger import load_ledger, published_clip_uids, published_source_songs
from short_clips.offsets import load_setlist_offsets, resolve_setlist_offset
from short_clips.plan import plan_clip_set
from short_clips.policy import load_selection_policy
from short_clips.catalog import next_rotation_for_publish, resolve_candidates
from short_clips.publish_schedule import build_week_schedule, write_schedule
from short_clips.hook_resolve import find_alternate_hook_start, resolve_hook_start_sec
from short_clips.rejected import (
    rejected_clip_uids,
    rejected_source_song_pairs,
    source_song_pair_rejected,
    rejected_starts_for_source,
    skipped_rotation_songs,
    song_skipped_for_day,
)
from short_clips.seo import build_seo_package

DEFAULT_MEDIA_ROOT = Path("/tmp/derf-media/vk")
FALLBACK_AFTER_REJECTS_ON_MASTER = 3


def _full_show_blocks_hook(
    policy: Any,
    offsets: Any,
    candidates_by_url: dict[str, Mapping[str, Any]],
    source_url: str,
    song: str,
) -> bool:
    """Return whether energy hook must not run on this full-show master for ``song``."""
    master = candidates_by_url.get(source_url) or {}
    return policy.source_is_full_show(master) and resolve_setlist_offset(
        offsets, source_url, song
    ) is None


def _try_fallback_master(
    policy: Any,
    offsets: Any,
    candidates_by_url: dict[str, Mapping[str, Any]],
    clip: dict[str, Any],
    *,
    duration: int,
    media_root: Path,
    known_uids: set[str],
    rejected_path: Path,
) -> dict[str, Any] | None:
    """Pick hook on the next ranked ``source_url`` when the primary master is exhausted."""
    primary = str(clip.get("source_url") or "")
    for fb in clip.get("fallbacks") or ():
        if not isinstance(fb, dict):
            continue
        url = str(fb.get("source_url") or "").strip()
        if not url or url == primary:
            continue
        trial: dict[str, Any] = {
            **clip,
            "source_url": url,
            "start_sec": None,
            "needs_decision": True,
            "strategy_id": "hook_window_search",
        }
        if fb.get("score") is not None:
            trial["score"] = fb["score"]
        if fb.get("mix_label"):
            trial["mix_label"] = fb["mix_label"]
        song_name = str(clip.get("song") or "")
        if _full_show_blocks_hook(policy, offsets, candidates_by_url, url, song_name):
            continue
        hook = resolve_hook_start_sec(policy, trial, media_root)
        if hook.get("start_sec") is None:
            continue
        trial["start_sec"] = int(hook["start_sec"])
        trial["needs_decision"] = False
        trial["decision_reason"] = ""
        uid = clip_uid(url, int(trial["start_sec"]), duration)
        rejected_on_fb = rejected_starts_for_source(rejected_path, url)
        if uid in known_uids:
            alt = find_alternate_hook_start(
                policy,
                trial,
                media_root,
                known_uids,
                rejected_starts=rejected_on_fb,
            )
            if alt.get("start_sec") is None:
                continue
            trial["start_sec"] = int(alt["start_sec"])
            uid = clip_uid(url, int(trial["start_sec"]), duration)
        if uid in known_uids:
            continue
        trial["clip_uid"] = uid
        return trial
    return None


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
    rejected_path = schedule_config_path.parent / "rejected-clips.jsonl"
    known_uids = published_clip_uids(ledger) | rejected_clip_uids(rejected_path)
    rejected_takes = rejected_source_song_pairs(rejected_path)
    skip_songs_today = skipped_rotation_songs(rejected_path, on)
    tiktok_source_songs = published_source_songs(ledger, platform="tiktok")
    set_dir_template = str(schedule_config.get("set_dir_template") or "/tmp/derf-short-clips/{week_id}/{anchor}")
    week_id = on.isoformat()

    skipped: list[dict[str, str]] = []
    needs_decision = False
    chosen: dict[str, Any] | None = None
    candidates_by_url = {
        str(row.get("source_url") or ""): row for row in candidates if row.get("source_url")
    }

    for song in rotation:
        if song_skipped_for_day(song, skip_songs_today):
            skipped.append({"song": song, "reason": "owner skipped this song for today"})
            continue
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
        source_url = str(clip.get("source_url") or "")
        if source_song_pair_rejected(rejected_takes, source_url, song):
            duration_probe = int(clip.get("duration_sec") or policy.duration_sec)
            fb_only = _try_fallback_master(
                policy,
                offsets,
                candidates_by_url,
                clip,
                duration=duration_probe,
                media_root=DEFAULT_MEDIA_ROOT,
                known_uids=known_uids,
                rejected_path=rejected_path,
            )
            if fb_only is None:
                skipped.append({"song": song, "reason": "primary master rejected; no fallback hook"})
                continue
            clip = fb_only
            source_url = str(clip["source_url"])
        if clip.get("skipped"):
            skipped.append({"song": song, "reason": str(clip.get("decision_reason") or "skipped")})
            continue
        if clip.get("needs_decision") or clip.get("start_sec") is None:
            if not source_url:
                skipped.append({"song": song, "reason": clip.get("decision_reason") or "no eligible source"})
                continue
            if _full_show_blocks_hook(policy, offsets, candidates_by_url, source_url, song):
                skipped.append(
                    {
                        "song": song,
                        "reason": "full-show master without setlist_offset for this song",
                    }
                )
                continue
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
        rejected_on_master = rejected_starts_for_source(rejected_path, source_url)
        if uid in known_uids:
            picked: dict[str, Any] | None = None
            if len(rejected_on_master) >= FALLBACK_AFTER_REJECTS_ON_MASTER:
                picked = _try_fallback_master(
                    policy,
                    offsets,
                    candidates_by_url,
                    clip,
                    duration=duration,
                    media_root=DEFAULT_MEDIA_ROOT,
                    known_uids=known_uids,
                    rejected_path=rejected_path,
                )
            if picked is None:
                alt = find_alternate_hook_start(
                    policy,
                    clip,
                    DEFAULT_MEDIA_ROOT,
                    known_uids,
                    rejected_starts=rejected_on_master,
                )
                if alt.get("start_sec") is not None:
                    clip["start_sec"] = int(alt["start_sec"])
                    clip["strategy_id"] = alt.get("strategy_id", "hook_window_search")
                    uid = clip_uid(str(clip["source_url"]), int(clip["start_sec"]), duration)
                    picked = clip if uid not in known_uids else None
            if picked is not None:
                clip = picked
                uid = str(clip["clip_uid"]) if clip.get("clip_uid") else clip_uid(
                    str(clip["source_url"]), int(clip["start_sec"]), duration
                )
                clip["clip_uid"] = uid
                source_url = str(clip["source_url"])
            else:
                fallback = _try_fallback_master(
                    policy,
                    offsets,
                    candidates_by_url,
                    clip,
                    duration=duration,
                    media_root=DEFAULT_MEDIA_ROOT,
                    known_uids=known_uids,
                    rejected_path=rejected_path,
                )
                if fallback is not None:
                    clip = fallback
                    uid = str(clip["clip_uid"])
                    source_url = str(clip["source_url"])
                else:
                    skipped.append(
                        {
                            "song": song,
                            "reason": "no strong window on primary or fallback masters",
                        }
                    )
                    continue
        if uid in known_uids:
            skipped.append({"song": song, "reason": f"clip_uid {uid} already published"})
            continue
        from short_clips.plan import slug_for

        clip["clip_uid"] = uid
        event_date = str(clip.get("date") or "").strip()
        slug = slug_for(song)
        clip["output_file"] = (
            f"01-{slug}-{event_date}.mp4" if event_date else f"01-{slug}.mp4"
        )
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