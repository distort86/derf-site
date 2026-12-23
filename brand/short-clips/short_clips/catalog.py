"""Discover and rank official concert videos from the public site gallery."""

from __future__ import annotations

import json
import re
import time
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping

import yaml

from short_clips.ledger import load_ledger, published_source_songs
from short_clips.plan import score_candidate
from short_clips.policy import SelectionPolicy, load_selection_policy

DEFAULT_MEDIA_URL = "https://derfband.com/api/v1/media/list?lang=en&media_type=video"
REHEARSAL_MARKERS = ("репетиция", "rehearsal", "announcement", "анонс")
FULL_SHOW_MARKERS = ("full show", "full concert", "полный концерт", "official live, fu")
DATE_IN_TITLE = re.compile(r"(\d{4}-\d{2}-\d{2})|(\d{2}\.\d{2}\.\d{4})")
SONG_PREFIX = re.compile(r"^D\.E\.R\.F\.\s*[-—]\s*(.+)$", re.IGNORECASE)


def fetch_media_list(url: str = DEFAULT_MEDIA_URL, timeout_sec: float = 60) -> list[dict[str, Any]]:
    """Return raw gallery rows from the band site API."""
    request = urllib.request.Request(url, headers={"User-Agent": "derf-short-clips/1"})
    with urllib.request.urlopen(request, timeout=timeout_sec) as response:
        payload = json.load(response)
    if not isinstance(payload, list):
        raise ValueError("media list must be an array")
    return [dict(row) for row in payload if isinstance(row, dict)]


def parse_title_fields(title: str) -> dict[str, Any]:
    """Extract song, concert date, and flags from a gallery title."""
    text = (title or "").strip()
    lower = text.lower()
    full_show = any(marker in lower for marker in FULL_SHOW_MARKERS)
    rehearsal = any(marker in lower for marker in REHEARSAL_MARKERS)
    concert_date: str | None = None
    match = DATE_IN_TITLE.search(text)
    if match:
        raw = match.group(1) or match.group(2)
        if raw and "." in raw:
            day, month, year = raw.split(".")
            concert_date = f"{year}-{month}-{day}"
        else:
            concert_date = raw
    song: str | None = None
    prefix = SONG_PREFIX.match(text)
    if prefix and not full_show:
        tail = prefix.group(1).strip()
        song = tail.split("(")[0].split(",")[0].strip()
        song = song.lstrip("-— ").strip()
        if song.lower().startswith("на "):
            song = None
    venue = _guess_venue(text)
    return {
        "song": song,
        "date": concert_date,
        "venue": venue,
        "full_show": full_show,
        "rehearsal": rehearsal,
    }


def _guess_venue(title: str) -> str | None:
    lowered = title.lower()
    for needle, label in (
        ("страсть фест", "Strast Fest"),
        ("strast fest", "Strast Fest"),
        ("ионотека", "Ионотека"),
        ("ionoteka", "Ионотека"),
        ("money honey", "Money Honey"),
        ("jam fest", "Jam Fest"),
        ("fish fabrique", "Fish Fabrique"),
        ("гаражсарай", "ГаражСарай"),
        ("hideout", "Hideout"),
    ):
        if needle in lowered:
            return label
    paren = re.search(r"\([^)]+\)", title)
    if paren:
        inner = paren.group(0)[1:-1]
        if "фест" in inner.lower() or "fest" in inner.lower():
            parts = [segment.strip() for segment in inner.split(",")]
            for segment in reversed(parts):
                low = segment.lower()
                if DATE_IN_TITLE.search(segment):
                    continue
                if low.startswith(("спб", "санкт", "saint", "st petersburg", "st. petersburg")):
                    continue
                if len(segment) > 2:
                    return segment
    return None


def gallery_row_to_candidate(row: Mapping[str, Any]) -> dict[str, Any] | None:
    """Map one API row to a selection-policy candidate."""
    url = str(row.get("url") or "").strip()
    if not url:
        return None
    title = str(row.get("title") or row.get("album_title") or "").strip()
    if not title:
        return None
    fields = parse_title_fields(title)
    if fields["rehearsal"]:
        return None
    source = str(row.get("source") or "").lower()
    description = str(row.get("caption") or row.get("alt_text") or "")
    views = int(row.get("view_count") or 0)
    return {
        "source_url": url,
        "title": title,
        "description": description,
        "views": views,
        "venue": fields["venue"],
        "date": fields["date"],
        "song": fields["song"],
        "full_show": fields["full_show"],
        "duration_sec": row.get("duration_sec"),
        "width": row.get("width"),
        "height": row.get("height"),
        "gallery_id": row.get("id"),
        "gallery_source": source,
    }


def recency_boost(candidate: Mapping[str, Any], as_of: date) -> float:
    """Higher score for newer concert dates."""
    recorded = candidate.get("date")
    if not recorded:
        return 0.0
    try:
        recorded_on = date.fromisoformat(str(recorded))
    except ValueError:
        return 0.0
    age_days = max(0, (as_of - recorded_on).days)
    return max(0.0, 1_000_000 - age_days * 2_000)


# Below any normal policy + recency wins; Svezhest board mixes stay second queue.
DEPRIORITIZED_CATALOG_PENALTY = 2_500_000.0


def catalog_rank(policy: SelectionPolicy, candidate: Mapping[str, Any], as_of: date) -> float:
    """Rank gallery items: policy score, recency, and production cues."""
    base = score_candidate(policy, candidate)
    boost = recency_boost(candidate, as_of)
    if policy.matching_deprioritized_event(candidate) is not None:
        boost -= DEPRIORITIZED_CATALOG_PENALTY
    text = f"{candidate.get('title')} {candidate.get('description')}".lower()
    if any(pattern.lower() in text for pattern in policy.prefer_credit_patterns):
        boost += 50_000
    if candidate.get("full_show"):
        boost -= 10_000
    height = int(candidate.get("height") or 0)
    if height >= 1080:
        boost += 5_000
    elif height >= 720:
        boost += 1_000
    if str(candidate.get("gallery_source") or "") == "vk":
        boost += 2_000
    return base + boost


def build_catalog(
    policy: SelectionPolicy,
  *,
    media_url: str = DEFAULT_MEDIA_URL,
    as_of: date | None = None,
) -> dict[str, Any]:
    """Fetch, filter, and rank candidates; derive rotation order."""
    today = as_of or date.today()
    rows = fetch_media_list(media_url)
    candidates: list[dict[str, Any]] = []
    for row in rows:
        candidate = gallery_row_to_candidate(row)
        if candidate is None:
            continue
        if not policy.host_is_allowed(str(candidate["source_url"])):
            continue
        if policy.source_is_blocked(candidate):
            continue
        candidate["catalog_score"] = round(catalog_rank(policy, candidate, today), 2)
        candidates.append(candidate)
    candidates.sort(key=lambda item: float(item["catalog_score"]), reverse=True)

    rotation = auto_rotation(candidates, today)
    return {
        "synced_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "as_of": today.isoformat(),
        "media_url": media_url,
        "candidate_count": len(candidates),
        "rotation": rotation,
        "candidates": candidates,
    }


def auto_rotation(candidates: list[Mapping[str, Any]], as_of: date) -> list[str]:
    """Songs ordered by the best ranked source for each title."""
    best_per_song: dict[str, float] = {}
    for row in candidates:
        song = str(row.get("song") or "").strip()
        if not song or row.get("full_show"):
            continue
        score = float(row.get("catalog_score") or 0)
        if song not in best_per_song or score > best_per_song[song]:
            best_per_song[song] = score
    ordered = sorted(best_per_song.items(), key=lambda item: item[1], reverse=True)
    return [song for song, _score in ordered]


def next_rotation_for_publish(
    catalog: Mapping[str, Any],
    ledger_path: Path,
    *,
    platform: str = "tiktok",
) -> list[str]:
    """Drop songs already on ``platform`` for the same VK/YouTube master."""
    published = published_source_songs(load_ledger(ledger_path), platform=platform)
    published_songs = {song for (source, song) in published}
    rotation = [str(s) for s in catalog.get("rotation") or ()]
    return [song for song in rotation if song not in published_songs]


def load_sources_config(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"version": 2, "catalog": {"auto": True}}
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}


def resolve_candidates(
    package_root: Path,
  *,
    policy_path: Path | None = None,
    sources_path: Path | None = None,
    as_of: date | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Return merged catalog + rotation for planners (cached on disk)."""
    policy = load_selection_policy(policy_path or package_root / "selection-policy.yaml")
    sources_path = sources_path or package_root / "sources.yaml"
    config = load_sources_config(sources_path)
    catalog_cfg = dict(config.get("catalog") or {})
    auto = catalog_cfg.get("auto", True)
    cache_path = package_root / ".cache" / "catalog.json"
    cache_hours = float(catalog_cfg.get("cache_hours") or 24)
    media_url = str(catalog_cfg.get("media_list_url") or DEFAULT_MEDIA_URL)

    catalog: dict[str, Any] | None = None
    if cache_path.is_file() and not force_refresh:
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            synced = cached.get("synced_at")
            if isinstance(cached, dict) and synced:
                age = time.time() - _parse_iso_ts(synced)
                if age < cache_hours * 3600:
                    catalog = cached
        except (json.JSONDecodeError, OSError, ValueError):
            catalog = None

    if catalog is None and auto:
        catalog = build_catalog(policy, media_url=media_url, as_of=as_of)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")

    static_candidates = [dict(row) for row in config.get("candidates") or ()]
    static_rotation = [str(s) for s in config.get("rotation") or ()]
    if catalog is None:
        return {
            "rotation": static_rotation,
            "candidates": static_candidates,
            "catalog": None,
        }

    merged = list(catalog.get("candidates") or ())
    seen_urls = {str(row.get("source_url")) for row in merged}
    for row in static_candidates:
        url = str(row.get("source_url") or "")
        if url and url not in seen_urls:
            merged.append(row)
    rotation = list(catalog.get("rotation") or static_rotation)
    return {"rotation": rotation, "candidates": merged, "catalog": catalog}


def _parse_iso_ts(value: str) -> float:
    cleaned = value.replace("Z", "+00:00")
    return datetime.fromisoformat(cleaned).timestamp()


def write_generated_sources(package_root: Path, catalog: Mapping[str, Any]) -> Path:
    """Persist human-readable YAML snapshot for inspection."""
    out = package_root / "sources.generated.yaml"
    body = {
        "version": 2,
        "synced_at": catalog.get("synced_at"),
        "rotation": catalog.get("rotation"),
        "candidates": catalog.get("candidates"),
    }
    out.write_text(yaml.safe_dump(body, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out