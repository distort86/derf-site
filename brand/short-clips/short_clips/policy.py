"""Load and query the versioned short-clip selection policy."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlparse

import yaml

OFFICIAL_VK_HOSTS = frozenset({"vkvideo.ru", "vk.com", "www.vk.com", "www.vkvideo.ru"})


@dataclass(frozen=True)
class BlockedEvent:
    """One concert event that automation must not clip without a person."""

    name: str
    date: str | None
    unmixed_live: bool
    match_tokens: tuple[str, ...]


@dataclass(frozen=True)
class AvoidFade:
    """Head, tail, and silence limits applied after an in-point is chosen."""

    skip_head_sec: float
    skip_tail_sec: float
    silence_hold_sec: float
    silence_rms: float


@dataclass(frozen=True)
class HookWindowSearch:
    """Parameters for the audio-energy in-point search."""

    search_span_sec: float
    sample_count: int
    metric: str
    flat_energy_ratio: float


@dataclass(frozen=True)
class CropPreset:
    """A named vertical crop for one source frame size."""

    preset_id: str
    source_width: int
    source_height: int
    crop: str


@dataclass(frozen=True)
class SelectionPolicy:
    """Machine-readable source, in-point, crop, and diversity rules."""

    version: int
    duration_sec: int
    max_duration_sec: int
    min_views: int
    max_age_days: int | None
    tie_score_ratio: float
    repeat_song_days: int
    max_clips_per_concert_date: int
    black_pixel_reject_ratio: float
    allowed_hosts: frozenset[str]
    official_owner_ids: frozenset[str]
    official_youtube_markers: tuple[str, ...]
    prefer_credit_patterns: tuple[str, ...]
    blocked_source_urls: frozenset[str]
    blocked_events: tuple[BlockedEvent, ...]
    deprioritized_events: tuple[BlockedEvent, ...]
    strategy_order: tuple[str, ...]
    hook_window_search: HookWindowSearch
    avoid_fade: AvoidFade
    crop_presets: tuple[CropPreset, ...]

    def host_is_allowed(self, source_url: str) -> bool:
        """Return whether ``source_url`` is on an allowed host."""
        host = urlparse(source_url).hostname or ""
        return host.lower() in self.allowed_hosts

    def source_is_official(self, candidate: Mapping[str, Any]) -> bool:
        """Return whether ``candidate`` is an official community upload."""
        source_url = str(candidate.get("source_url") or "")
        host = (urlparse(source_url).hostname or "").lower()
        if host in OFFICIAL_VK_HOSTS:
            return any(owner_id in source_url for owner_id in self.official_owner_ids)
        return any(marker in source_url for marker in self.official_youtube_markers)

    def _matching_event(
        self,
        candidate: Mapping[str, Any],
        events: tuple[BlockedEvent, ...],
    ) -> BlockedEvent | None:
        haystack = candidate_text(candidate)
        recorded = str(candidate.get("date") or "")
        for event in events:
            if any(token.lower() in haystack for token in event.match_tokens):
                return event
            if event.date and recorded == event.date and event.name.lower() in haystack:
                return event
        return None

    def matching_blocked_event(self, candidate: Mapping[str, Any]) -> BlockedEvent | None:
        """Return the blocked event that matches ``candidate``, if any."""
        return self._matching_event(candidate, self.blocked_events)

    def matching_deprioritized_event(self, candidate: Mapping[str, Any]) -> BlockedEvent | None:
        """Return a second-queue event (e.g. unmixed festival board mix)."""
        return self._matching_event(candidate, self.deprioritized_events)

    def source_url_is_blocked(self, source_url: str) -> bool:
        """Return whether this VK/YouTube URL is banned for shorts."""
        url = (source_url or "").strip().rstrip("/")
        if not url:
            return False
        for banned in self.blocked_source_urls:
            if url == banned or url == banned.rstrip("/"):
                return True
        return False

    def source_is_blocked(self, candidate: Mapping[str, Any]) -> bool:
        """Return whether ``candidate`` is banned by URL or blocked event."""
        if self.source_url_is_blocked(str(candidate.get("source_url") or "")):
            return True
        return self.matching_blocked_event(candidate) is not None

    def mix_label(self, candidate: Mapping[str, Any]) -> str:
        """Return ``mixed``, ``unmixed``, or ``unknown`` for ``candidate``."""
        event = self.matching_blocked_event(candidate) or self.matching_deprioritized_event(candidate)
        if event is not None and event.unmixed_live:
            return "unmixed"
        haystack = candidate_text(candidate)
        if any(pattern.lower() in haystack for pattern in self.prefer_credit_patterns):
            return "mixed"
        return "unknown"

    def source_is_full_show(self, candidate: Mapping[str, Any]) -> bool:
        """Return whether ``candidate`` is a full-concert file."""
        if candidate.get("full_show") is True:
            return True
        haystack = candidate_text(candidate)
        return "full show" in haystack or "full concert" in haystack

    def crop_preset_for(self, candidate: Mapping[str, Any]) -> str | None:
        """Return the crop preset id that matches the candidate frame size."""
        width = candidate.get("width")
        height = candidate.get("height")
        for preset in self.crop_presets:
            if preset.source_width == width and preset.source_height == height:
                return preset.preset_id
        return None


def candidate_text(candidate: Mapping[str, Any]) -> str:
    """Return the lower-cased title, description, venue, and date of a candidate."""
    parts = (
        candidate.get("title"),
        candidate.get("description"),
        candidate.get("venue"),
        candidate.get("date"),
        candidate.get("song"),
    )
    return " ".join(str(part) for part in parts if part).lower()


def load_selection_policy(path: Path) -> SelectionPolicy:
    """Read ``selection-policy.yaml`` into a :class:`SelectionPolicy`.

    Args:
        path: Policy file path.

    Returns:
        The parsed policy.

    Raises:
        ValueError: If a required field is missing or has the wrong type.
        OSError: If ``path`` cannot be read.
    """
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("selection policy must be a mapping")
    def _load_events(key: str) -> tuple[BlockedEvent, ...]:
        return tuple(
            BlockedEvent(
                name=str(item["name"]),
                date=str(item["date"]) if item.get("date") else None,
                unmixed_live=bool(item.get("unmixed_live")),
                match_tokens=tuple(str(token) for token in item.get("match") or ()),
            )
            for item in raw.get(key) or ()
        )

    blocked = _load_events("blocked_events")
    deprioritized = _load_events("deprioritized_events")
    search = raw["hook_window_search"]
    fade = raw["avoid_fade"]
    presets = tuple(
        CropPreset(
            preset_id=preset_id,
            source_width=int(body["source_width"]),
            source_height=int(body["source_height"]),
            crop=str(body["crop"]),
        )
        for preset_id, body in (raw.get("crop_presets") or {}).items()
    )
    max_age = raw.get("max_age_days")
    return SelectionPolicy(
        version=int(raw["version"]),
        duration_sec=int(raw["duration_sec"]),
        max_duration_sec=int(raw["max_duration_sec"]),
        min_views=int(raw.get("min_views") or 0),
        max_age_days=int(max_age) if max_age is not None else None,
        tie_score_ratio=float(raw["tie_score_ratio"]),
        repeat_song_days=int(raw["repeat_song_days"]),
        max_clips_per_concert_date=int(raw["max_clips_per_concert_date"]),
        black_pixel_reject_ratio=float(raw["black_pixel_reject_ratio"]),
        allowed_hosts=frozenset(str(host).lower() for host in raw["allowed_hosts"]),
        official_owner_ids=frozenset(str(owner) for owner in raw["official_owner_ids"]),
        official_youtube_markers=tuple(str(marker) for marker in raw["official_youtube_markers"]),
        prefer_credit_patterns=tuple(str(pattern) for pattern in raw["prefer_credit_patterns"]),
        blocked_source_urls=frozenset(
            str(url).strip().rstrip("/") for url in raw.get("blocked_source_urls") or ()
        ),
        blocked_events=blocked,
        deprioritized_events=deprioritized,
        strategy_order=tuple(str(item) for item in raw["strategy_order"]),
        hook_window_search=HookWindowSearch(
            search_span_sec=float(search["search_span_sec"]),
            sample_count=int(search["sample_count"]),
            metric=str(search["metric"]),
            flat_energy_ratio=float(search["flat_energy_ratio"]),
        ),
        avoid_fade=AvoidFade(
            skip_head_sec=float(fade["skip_head_sec"]),
            skip_tail_sec=float(fade["skip_tail_sec"]),
            silence_hold_sec=float(fade["silence_hold_sec"]),
            silence_rms=float(fade["silence_rms"]),
        ),
        crop_presets=presets,
    )
