"""Platform-tuned caption packages for reach and search."""

from __future__ import annotations

from typing import Any, Mapping

from short_clips.captions import build_caption, full_video_url, live_context_phrase

CORE_TAGS_EN = (
    "#derf",
    "#metal",
    "#heavymetal",
    "#livemusic",
    "#shorts",
    "#rock",
    "#live",
)
CORE_TAGS_RU = (
    "#метал",
    "#хевиметал",
    "#рок",
    "#концерт",
    "#лайв",
    "#питер",
    "#спб",
)
TIKTOK_TAGS = (
    "#fyp",
    "#foryou",
    "#metaltok",
    "#metalcore",
    "#bandtok",
    "#liveband",
    "#guitar",
    "#drums",
    "#festivalseason",
)
YT_TAGS = (
    "#youtubeshorts",
    "#metalband",
    "#DERF",
    "#livemetal",
    "#rockmusic",
    "#guitarist",
    "#concert",
)
VK_TAGS = ("#фестиваль", "#живойзвук", "#гитара", "#DERF", "#heavymetal")
IG_TAGS = (
    "#reels",
    "#metalmusic",
    "#band",
    "#guitarist",
    "#liveconcert",
    "#festivallife",
    "#spb",
)


def build_seo_package(clip: Mapping[str, Any]) -> dict[str, Any]:
    """Return per-platform titles, descriptions, and hashtag lines.

    Args:
        clip: Planned clip row with ``song``, ``venue``, ``date``, ``source_url``.

    Returns:
        Mapping with ``base`` and one entry per platform.
    """
    base = build_caption(clip)
    song = str(clip.get("song") or "D.E.R.F.")
    context = live_context_phrase(clip)
    venue_raw = clip.get("venue")
    venue = str(venue_raw).strip() if venue_raw else ""
    if venue.lower() in {"", "live", "none", "null"}:
        venue = ""
    recorded = str(clip.get("date") or "")
    full_video = base["full_video"]

    hook = f"D.E.R.F. — {song}, {context}"
    tiktok_body = (
        f"{hook}\n"
        f"Full concert clip on VK ↑\n"
        f"{full_video}\n"
        + " ".join(CORE_TAGS_EN + TIKTOK_TAGS)
    )
    youtube_title = f"{song} | D.E.R.F. {context}"[:100]
    youtube_body = (
        "#Shorts\n"
        f"D.E.R.F. — {song}, {context}.\n"
        f"Watch the full recording: {full_video}\n"
        "Subscribe for more live metal from Saint Petersburg.\n"
        + " ".join(CORE_TAGS_EN + YT_TAGS)
    )
    vk_context = context[:1].upper() + context[1:] if context else "Live"
    vk_body = (
        f"D.E.R.F. — {song}\n"
        f"{vk_context}.\n"
        f"Полное видео: {full_video}\n"
        + " ".join(CORE_TAGS_EN + CORE_TAGS_RU + VK_TAGS)
    )
    ig_body = (
        f"{hook}\n"
        f"Link in caption → full video on VK.\n"
        f"{full_video}\n"
        + " ".join(CORE_TAGS_EN + IG_TAGS)
    )

    return {
        "clip_uid": clip.get("clip_uid"),
        "song": song,
        "base": base,
        "platforms": {
            "tiktok": {
                "title": base["title"],
                "description": _fit_tiktok(tiktok_body),
                "full_video": full_video,
                "seo_notes": "Lead with song hook; 5–8 hashtags; full_video in body.",
            },
            "youtube": {
                "title": youtube_title,
                "description": _fit_youtube(youtube_body),
                "full_video": full_video,
                "seo_notes": "Shorts wave: one upload-short --platform youtube per anchor only — never a second Studio «Видео» upload of the same file. #Shorts in description; full_video + subscribe CTA.",
            },
            "vk": {
                "title": base["title"],
                "description": vk_body,
                "full_video": full_video,
                "seo_notes": "English band name + optional RU hashtags; VK link prominent.",
            },
            "instagram": {
                "title": base["title"],
                "description": _fit_instagram(ig_body),
                "full_video": full_video,
                "seo_notes": "Shorter body; Reels discovery tags.",
            },
        },
    }


def _fit_tiktok(text: str, limit: int = 2200) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _fit_youtube(text: str, limit: int = 5000) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _fit_instagram(text: str, limit: int = 2200) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."