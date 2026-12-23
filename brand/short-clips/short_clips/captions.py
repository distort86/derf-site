"""Build issue #96 caption JSON from a planned clip row."""

from __future__ import annotations

from typing import Any, Mapping


def full_video_url(source_url: str) -> str:
    """Return a public VK Video URL suitable for ``full_video`` (gallery canonical)."""
    url = source_url.strip()
    if "vk.com/video-" in url and "vkvideo.ru" not in url:
        return url.replace("vk.com/video-", "vkvideo.ru/video-")
    return url


def live_context_phrase(clip: Mapping[str, Any]) -> str:
    """Return a British-English live line without redundant ``live at live``."""
    venue_raw = clip.get("venue")
    venue = str(venue_raw).strip() if venue_raw else ""
    if venue.lower() in {"", "live", "none", "null"}:
        venue = ""
    recorded = str(clip.get("date") or "").strip()
    if venue and recorded:
        return f"live at {venue}, {recorded}"
    if venue:
        return f"live at {venue}"
    if recorded:
        return f"live, {recorded}"
    return "live"


def build_caption(clip: Mapping[str, Any]) -> dict[str, str]:
    """Return ``title``, ``description``, and ``full_video`` for upload-short.

    Args:
        clip: One approved clip row from ``plan_clip_set``.

    Returns:
        Caption fields in British English.
    """
    song = str(clip.get("song") or "D.E.R.F.")
    context = live_context_phrase(clip)
    source_url = str(clip.get("source_url") or "")
    full_video = full_video_url(source_url)
    title = f"D.E.R.F. — {song}"
    description = (
        f"D.E.R.F. — {song}, {context}.\n"
        f"Full video: {full_video}\n"
        "#derf #metal #live #shorts"
    )
    return {"title": title, "description": description, "full_video": full_video}


def clip_to_caption_row(clip: Mapping[str, Any], file_name: str) -> dict[str, Any]:
    """Merge caption fields with ``file`` and ``song`` for ``captions.json``."""
    caption = build_caption(clip)
    return {
        "file": file_name,
        "song": str(clip.get("song") or ""),
        "title": caption["title"],
        "description": caption["description"],
        "full_video": caption["full_video"],
    }