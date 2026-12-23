"""Auto catalog from derfband.com gallery."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHORT_CLIPS = REPO_ROOT / "brand" / "short-clips"
sys.path.insert(0, str(SHORT_CLIPS))

from short_clips.catalog import catalog_rank, parse_title_fields, recency_boost
from short_clips.policy import load_selection_policy


def test_parse_ionoteka_song():
    fields = parse_title_fields("D.E.R.F. - Schmerz (Санкт-Петербург, Ионотека, 01.10.2025)")
    assert fields["song"] == "Schmerz"
    assert fields["date"] == "2025-10-01"
    assert fields["rehearsal"] is False


def test_parse_strast_fest_venue():
    fields = parse_title_fields("D.E.R.F. - Time of Requital (СПб, Страсть Фест 21.08.2026)")
    assert fields["song"] == "Time of Requital"
    assert fields["venue"] == "Strast Fest"
    assert fields["date"] == "2026-08-21"


def test_parse_rehearsal_filtered():
    fields = parse_title_fields("D.E.R.F. - Time of Requital (репетиция 2023-11-19)")
    assert fields["rehearsal"] is True


def test_recency_boost_prefers_newer():
    older = recency_boost({"date": "2024-01-01"}, date(2026, 1, 1))
    newer = recency_boost({"date": "2025-10-01"}, date(2026, 1, 1))
    assert newer > older


def test_svezhest_fest_ranks_below_ionoteka_for_same_song():
    policy = load_selection_policy(SHORT_CLIPS / "selection-policy.yaml")
    as_of = date(2026, 12, 23)
    ionoteka = {
        "source_url": "https://vkvideo.ru/video-211531138_456239141",
        "title": "D.E.R.F. - Memory (Санкт-Петербург, Ионотека, 01.10.2025)",
        "description": "Mixed by Viktor Levchenko.",
        "views": 400,
        "venue": "Ионотека",
        "date": "2025-10-01",
        "song": "Memory",
    }
    svezhest = {
        "source_url": "https://vkvideo.ru/video-211531138_456239204",
        "title": "D.E.R.F. - Memory (СПб, «Свежесть Фест», Fish Fabrique, 2026-12-19)",
        "description": "Festival capture.",
        "views": 900,
        "venue": "Fish Fabrique",
        "date": "2026-12-19",
        "song": "Memory",
    }
    assert catalog_rank(policy, svezhest, as_of) < catalog_rank(policy, ionoteka, as_of)