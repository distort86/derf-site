"""SEO caption packages for daily shorts."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHORT_CLIPS = REPO_ROOT / "brand" / "short-clips"
sys.path.insert(0, str(SHORT_CLIPS))

from short_clips.seo import build_seo_package


def test_seo_includes_full_video_on_tiktok():
    clip = {
        "song": "Schmerz",
        "venue": "Ионотека",
        "date": "2025-10-01",
        "source_url": "https://vkvideo.ru/video-211531138_456239141",
        "clip_uid": "abc",
    }
    pkg = build_seo_package(clip)
    tiktok = pkg["platforms"]["tiktok"]
    assert "vkvideo.ru/video-" in tiktok["description"]
    assert "#derf" in tiktok["description"]