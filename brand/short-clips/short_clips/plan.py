"""Apply the selection policy to candidate recordings and emit a draft clip set."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping

from short_clips.energy import search_hook_window
from short_clips.offsets import (
    SetlistOffsets,
    resolve_setlist_offset,
    resolve_song_upload_start,
)
from short_clips.policy import SelectionPolicy, candidate_text

OFFICIAL_SCORE_TIER = 1_000_000_000_000_000
MIX_SCORE_TIER = 1_000_000_000_000
SCOPE_SCORE_TIER = 1_000_000_000


def plan_clip_set(
    policy: SelectionPolicy,
    offsets: SetlistOffsets,
    request: Mapping[str, Any],
) -> dict[str, Any]:
    """Propose one draft clip per requested song.

    Args:
        policy: Loaded selection policy.
        offsets: Curated in-points.
        request: Songs, candidates, optional history, and optional duration.

    Returns:
        A draft clip set with ``approved: false`` on every row.

    Raises:
        ValueError: If the requested duration exceeds the Shorts safety margin.
    """
    duration_sec = int(request.get("duration_sec") or policy.duration_sec)
    if duration_sec > policy.max_duration_sec:
        raise ValueError(
            f"duration_sec {duration_sec} exceeds the {policy.max_duration_sec} s Shorts margin"
        )
    as_of = parse_iso_date(request.get("as_of"))
    published = list(request.get("published") or ())
    songs = [str(song) for song in request.get("songs") or ()]
    candidates = [dict(candidate) for candidate in request.get("candidates") or ()]
    clips: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    used_dates: set[str] = set()
    plan_reasons: list[str] = []

    for song in songs:
        if song_was_published_recently(song, published, as_of, policy.repeat_song_days):
            clips.append(
                {
                    "song": song,
                    "skipped": True,
                    "approved": False,
                    "decision_reason": f"{song} was published within {policy.repeat_song_days} days",
                }
            )
            continue
        song_candidates = [
            row for row in candidates if candidate_covers_song(policy, offsets, row, song)
        ]
        blocked_rows = [row for row in song_candidates if policy.source_is_blocked(row)]
        for row in blocked_rows:
            rejected.append(
                {
                    "song": song,
                    "source_url": row.get("source_url"),
                    "reason": "blocked_event",
                }
            )
        if blocked_source_in_top_quartile(song_candidates, blocked_rows):
            plan_reasons.append("blocked event views are in the top quartile")
            clips.append(
                needs_decision_clip(
                    song,
                    "blocked event views are in the top quartile",
                )
            )
            continue
        eligible = [
            row
            for row in song_candidates
            if row not in blocked_rows
            and policy.host_is_allowed(str(row.get("source_url") or ""))
            and int(row.get("views") or 0) >= policy.min_views
            and source_is_recent_enough(policy, row, as_of)
        ]
        if not eligible:
            clips.append(needs_decision_clip(song, "no eligible source"))
            continue
        ranked = sorted(eligible, key=lambda row: score_candidate(policy, row), reverse=True)
        if top_two_need_mix_decision(policy, ranked):
            clip = draft_clip(policy, offsets, ranked[0], song, duration_sec, ranked[1:])
            clip["needs_decision"] = True
            clip["decision_reason"] = "top sources tie within 5% with different mix labels"
            clips.append(clip)
            continue
        chosen = pick_unused_concert_date(ranked, used_dates, policy.max_clips_per_concert_date)
        if chosen is None:
            clips.append(
                {
                    "song": song,
                    "skipped": True,
                    "approved": False,
                    "decision_reason": "concert date already used in this set",
                }
            )
            continue
        fallbacks = [row for row in ranked if row is not chosen]
        clip = draft_clip(policy, offsets, chosen, song, duration_sec, fallbacks)
        if clip.get("date"):
            used_dates.add(str(clip["date"]))
        clips.append(clip)

    status = "ready"
    if any(clip.get("needs_decision") for clip in clips) or plan_reasons:
        status = "NEEDS_DECISION"
    result = {
        "id": request.get("id") or "draft",
        "status": status,
        "duration_sec": duration_sec,
        "clips": clips,
        "rejected": rejected,
        "render_gates": {
            "black_pixel_reject_ratio": policy.black_pixel_reject_ratio,
        },
    }
    if plan_reasons:
        result["decision_reason"] = "; ".join(plan_reasons)
    return result


def draft_clip(
    policy: SelectionPolicy,
    offsets: SetlistOffsets,
    candidate: Mapping[str, Any],
    song: str,
    duration_sec: int,
    fallbacks: list[Mapping[str, Any]],
) -> dict[str, Any]:
    """Build one unapproved clip row for ``candidate``."""
    source_url = str(candidate.get("source_url") or "")
    start_sec, strategy_id, decision_reason = choose_in_point(
        policy, offsets, candidate, song, duration_sec
    )
    slug = slug_for(song)
    clip = {
        "song": song,
        "source_url": source_url,
        "start_sec": start_sec,
        "duration_sec": duration_sec,
        "strategy_id": strategy_id,
        "score": round(score_candidate(policy, candidate), 3),
        "mix_label": policy.mix_label(candidate),
        "date": candidate.get("date"),
        "venue": candidate.get("venue"),
        "crop_preset": policy.crop_preset_for(candidate),
        "preview_frame_paths": [
            f"frames/{slug}-start.jpg",
            f"frames/{slug}-mid.jpg",
        ],
        "fallbacks": [
            {
                "source_url": row.get("source_url"),
                "score": round(score_candidate(policy, row), 3),
                "mix_label": policy.mix_label(row),
            }
            for row in fallbacks
        ],
        "approved": False,
        "needs_decision": bool(decision_reason),
        "decision_reason": decision_reason,
    }
    return clip


def choose_in_point(
    policy: SelectionPolicy,
    offsets: SetlistOffsets,
    candidate: Mapping[str, Any],
    song: str,
    duration_sec: int,
) -> tuple[int | None, str, str]:
    """Return start, strategy id, and a decision reason if automation must stop."""
    source_url = str(candidate.get("source_url") or "")
    override = candidate.get("start_sec")
    if override is not None:
        return apply_fade(policy, candidate, int(override), duration_sec), "hook_window_manual", ""
    for strategy_id in policy.strategy_order:
        if strategy_id == "hook_window_manual":
            manual = resolve_song_upload_start(offsets, source_url, song)
            if manual is not None:
                return apply_fade(policy, candidate, manual, duration_sec), strategy_id, ""
        elif strategy_id == "setlist_offset" and policy.source_is_full_show(candidate):
            offset = resolve_setlist_offset(offsets, source_url, song)
            if offset is None:
                return None, strategy_id, "no setlist_offset for this full-show song"
            return apply_fade(policy, candidate, offset, duration_sec), strategy_id, ""
        elif strategy_id == "hook_window_search":
            audio_path = candidate.get("audio_path")
            if not audio_path:
                continue
            window = search_hook_window(Path(str(audio_path)), policy, duration_sec)
            if window.needs_decision:
                return window.start_sec, strategy_id, window.reason
            return apply_fade(policy, candidate, window.start_sec, duration_sec), strategy_id, ""
        elif strategy_id == "avoid_fade":
            continue
    if policy.source_is_full_show(candidate):
        return None, "setlist_offset", "no setlist_offset for this full-show song"
    return None, "hook_window_manual", "no curated in-point; preview grid required"


def apply_fade(
    policy: SelectionPolicy,
    candidate: Mapping[str, Any],
    start_sec: int,
    duration_sec: int,
) -> int:
    """Move ``start_sec`` out of the head and tail fade zones when the source length is known."""
    start = max(start_sec, int(policy.avoid_fade.skip_head_sec))
    duration = candidate.get("duration_sec")
    if duration is None:
        return start
    latest = int(duration) - int(policy.avoid_fade.skip_tail_sec) - duration_sec
    if latest >= policy.avoid_fade.skip_head_sec:
        return min(start, latest)
    return start


def mix_rank(policy: SelectionPolicy, candidate: Mapping[str, Any]) -> int:
    """Return a higher rank for a mixed capture than for an unknown or unmixed one."""
    return {"mixed": 2, "unknown": 1, "unmixed": 0}[policy.mix_label(candidate)]


def score_candidate(policy: SelectionPolicy, candidate: Mapping[str, Any]) -> float:
    """Return the comparable score for one eligible candidate.

    Official uploads outrank reposts, mixed captures outrank unknown or unmixed
    ones, song-scoped files outrank full shows, and view count breaks the rest.
    """
    official = 1 if policy.source_is_official(candidate) else 0
    scoped = 0 if policy.source_is_full_show(candidate) else 1
    views = float(candidate.get("views") or 0)
    return (
        official * OFFICIAL_SCORE_TIER
        + mix_rank(policy, candidate) * MIX_SCORE_TIER
        + scoped * SCOPE_SCORE_TIER
        + views
    )


def candidate_covers_song(
    policy: SelectionPolicy,
    offsets: SetlistOffsets,
    candidate: Mapping[str, Any],
    song: str,
) -> bool:
    """Return whether ``candidate`` can supply ``song``.

    Full-concert masters without a gallery ``song`` field only cover a title when
    ``setlist-offsets.yaml`` has an in-point for that ``(source_url, song)`` pair.
    Energy hook search must not invent a rotation song on an unmapped full show.
    """
    labelled = str(candidate.get("song") or "")
    if labelled:
        return labelled == song
    if policy.source_is_full_show(candidate):
        source_url = str(candidate.get("source_url") or "")
        return resolve_setlist_offset(offsets, source_url, song) is not None
    return song.lower() in candidate_text(candidate)


def blocked_source_in_top_quartile(
    song_candidates: list[Mapping[str, Any]],
    blocked_rows: list[Mapping[str, Any]],
) -> bool:
    """Return whether a blocked source sits in the top view quartile."""
    if not song_candidates or not blocked_rows:
        return False
    views = sorted(int(row.get("views") or 0) for row in song_candidates)
    threshold = views[int(0.75 * (len(views) - 1))]
    return any(int(row.get("views") or 0) >= threshold for row in blocked_rows)


def top_two_need_mix_decision(policy: SelectionPolicy, ranked: list[Mapping[str, Any]]) -> bool:
    """Return whether the top two view counts tie with different mix labels."""
    if len(ranked) < 2:
        return False
    first = float(ranked[0].get("views") or 0)
    second = float(ranked[1].get("views") or 0)
    peak = max(first, second)
    if peak <= 0:
        return False
    close = abs(first - second) / peak <= policy.tie_score_ratio
    different_mix = policy.mix_label(ranked[0]) != policy.mix_label(ranked[1])
    return close and different_mix


def pick_unused_concert_date(
    ranked: list[Mapping[str, Any]],
    used_dates: set[str],
    cap: int,
) -> Mapping[str, Any] | None:
    """Return the highest-ranked candidate whose concert date is still free."""
    if cap < 1:
        return ranked[0] if ranked else None
    for row in ranked:
        concert_date = str(row.get("date") or "")
        if concert_date and concert_date in used_dates:
            continue
        return row
    return None


def repeat_song_key(song: str) -> str:
    """Normalize catalog/rotation titles for ``repeat_song_days``."""
    text = song.strip()
    if not text:
        return text
    for ch in ("\u2014", "\u2013", "\u2212"):
        text = text.replace(ch, "-")
    for sep in (" -- ", " - ", ". "):
        if sep in text:
            return text.split(sep, 1)[0].strip()
    parts = text.split()
    if len(parts) >= 2 and len(parts[1]) == 10 and parts[1][4] == "-":
        return parts[0]
    return text


def distinct_eligible_song_keys(
    candidates: list[Mapping[str, Any]],
    policy: SelectionPolicy,
) -> frozenset[str]:
    """Distinct song titles that may still anchor a short (after policy blocks)."""
    keys: set[str] = set()
    for row in candidates:
        if not row.get("song") or policy.source_is_blocked(row):
            continue
        keys.add(repeat_song_key(str(row["song"])))
    return frozenset(keys)


def song_was_published_recently(
    song: str,
    published: list[Mapping[str, Any]],
    as_of: date | None,
    repeat_song_days: int,
) -> bool:
    """Return whether ``song`` already went out inside the repeat window."""
    if as_of is None or repeat_song_days <= 0:
        return False
    key = repeat_song_key(song)
    for row in published:
        if repeat_song_key(str(row.get("song") or "")) != key:
            continue
        published_on = parse_iso_date(row.get("date"))
        if published_on is None:
            continue
        if 0 <= (as_of - published_on).days < repeat_song_days:
            return True
    return False


def source_is_recent_enough(
    policy: SelectionPolicy,
    candidate: Mapping[str, Any],
    as_of: date | None,
) -> bool:
    """Return whether ``candidate`` is inside ``max_age_days`` when that limit is set."""
    if policy.max_age_days is None or as_of is None:
        return True
    recorded = parse_iso_date(candidate.get("date"))
    if recorded is None:
        return True
    return (as_of - recorded).days <= policy.max_age_days


def parse_iso_date(value: Any) -> date | None:
    """Parse ``YYYY-MM-DD`` or return ``None``."""
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def needs_decision_clip(song: str, reason: str) -> dict[str, Any]:
    """Return an unapproved clip row that a person must settle."""
    return {
        "song": song,
        "approved": False,
        "needs_decision": True,
        "decision_reason": reason,
        "fallbacks": [],
    }


def slug_for(song: str) -> str:
    """Return a filesystem slug for preview frame names."""
    cleaned = "".join(character.lower() if character.isalnum() else "-" for character in song)
    return "-".join(part for part in cleaned.split("-") if part)
