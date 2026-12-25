"""Clip-source selection policy, setlist offsets, and plan output (issue #235)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SHORT_CLIPS = REPO_ROOT / "brand" / "short-clips"
if str(SHORT_CLIPS) not in sys.path:
    sys.path.insert(0, str(SHORT_CLIPS))

from short_clips.energy import search_hook_window
from short_clips.offsets import load_setlist_offsets, resolve_setlist_offset
from short_clips.plan import candidate_covers_song, plan_clip_set
from short_clips.policy import load_selection_policy

POLICY_PATH = SHORT_CLIPS / "selection-policy.yaml"
OFFSETS_PATH = SHORT_CLIPS / "setlist-offsets.yaml"
STRATEGY_DOC = SHORT_CLIPS / "CLIP-SELECTION.md"
PLANNER = SHORT_CLIPS / "short-clips"
ENERGY_FIXTURE = SHORT_CLIPS / "fixtures" / "hook-energy.wav"
FLAT_FIXTURE = SHORT_CLIPS / "fixtures" / "flat-energy.wav"

IONOTEKA_SCHMERZ = {
    "source_url": "https://vkvideo.ru/video-211531138_456239141",
    "title": "D.E.R.F. - Schmerz (Санкт-Петербург, Ионотека, 01.10.2025)",
    "description": "Official community upload. Mixed by Viktor Levchenko.",
    "views": 800,
    "venue": "Ионотека",
    "date": "2025-10-01",
    "duration_sec": 272,
    "width": 1920,
    "height": 1080,
    "song": "Schmerz",
}
UMF_SCHMERZ = {
    "source_url": "https://vkvideo.ru/video-211531138_456239190",
    "title": "D.E.R.F. - Schmerz (Underground Metal Fest 2026-11-15)",
    "description": "Festival camera mix.",
    "views": 40,
    "venue": "Ионотека",
    "date": "2026-11-15",
    "duration_sec": 326,
    "width": 1280,
    "height": 720,
    "song": "Schmerz",
}
JAM_FEST_FULL_SHOW = {
    "source_url": "https://vkvideo.ru/video-211531138_456239142",
    "title": "D.E.R.F. на Jam Fest 26.10.2025 (Санкт-Петербург, Money Honey, official live, full show)",
    "description": "Full concert file.",
    "views": 2100,
    "venue": "Money Honey",
    "date": "2025-10-26",
    "duration_sec": 1564,
    "width": 1920,
    "height": 1080,
    "song": "Save Your Life",
    "full_show": True,
}
JAM_FEST_YOU = {
    "source_url": "https://vkvideo.ru/video-211531138_456239144",
    "title": "D.E.R.F. - You (Jam Fest 26.10.2025, Санкт-Петербург, Money Honey)",
    "description": "Song-scoped official upload.",
    "views": 900,
    "venue": "Money Honey",
    "date": "2025-10-26",
    "duration_sec": 270,
    "width": 1920,
    "height": 1080,
    "song": "You",
}
REPOST_SCHMERZ = {
    "source_url": "https://vkvideo.ru/video-123_456",
    "title": "Schmerz live rip",
    "description": "Repost.",
    "views": 50000,
    "venue": "Ионотека",
    "date": "2025-10-01",
    "duration_sec": 272,
    "width": 1920,
    "height": 1080,
    "song": "Schmerz",
}


@pytest.fixture(scope="module")
def policy():
    return load_selection_policy(POLICY_PATH)


@pytest.fixture(scope="module")
def offsets():
    return load_setlist_offsets(OFFSETS_PATH)


def test_committed_policy_and_offsets_exist():
    assert POLICY_PATH.is_file()
    assert OFFSETS_PATH.is_file()
    assert STRATEGY_DOC.is_file()
    assert PLANNER.is_file()
    assert ENERGY_FIXTURE.is_file()
    assert FLAT_FIXTURE.is_file()


def test_policy_loader_reads_duration_hosts_and_blocked_umf(policy):
    assert policy.version == 1
    assert policy.duration_sec == 35
    assert policy.max_duration_sec == 59
    assert "vkvideo.ru" in policy.allowed_hosts
    umf = next(event for event in policy.blocked_events if "Underground Metal Fest" in event.name)
    assert umf.unmixed_live is True
    assert umf.date == "2026-11-15"
    assert "2026-11-15" in umf.name
    premiere = next(event for event in policy.blocked_events if "Premiere Concert" in event.name)
    assert premiere.date == "2024-02-01"
    assert policy.strategy_order[0] == "hook_window_manual"
    assert "setlist_offset" in policy.strategy_order
    assert "hook_window_search" in policy.strategy_order


def test_blocked_umf_date_rejects_source(policy):
    assert policy.source_is_blocked(UMF_SCHMERZ) is True
    assert policy.source_is_blocked(IONOTEKA_SCHMERZ) is False


def test_setlist_offset_resolves_save_your_life_on_full_jam_fest_file(offsets):
    start_sec = resolve_setlist_offset(
        offsets,
        source_url=JAM_FEST_FULL_SHOW["source_url"],
        song="Save Your Life",
    )
    assert start_sec == 665


def test_energy_search_returns_stable_window_on_committed_fixture(policy):
    first = search_hook_window(ENERGY_FIXTURE, policy)
    second = search_hook_window(ENERGY_FIXTURE, policy)
    assert first.needs_decision is False
    assert first.start_sec == second.start_sec
    assert first.duration_sec == policy.duration_sec
    assert first.start_sec >= policy.avoid_fade.skip_head_sec
    assert first.start_sec == 20


def test_flat_energy_search_asks_for_a_decision(policy):
    result = search_hook_window(FLAT_FIXTURE, policy)
    assert result.needs_decision is True
    assert result.reason == "flat_energy"


def test_plan_prefers_ionoteka_schmerz_over_blocked_umf(policy, offsets):
    request = {
        "id": "issue-96-replay",
        "songs": ["Schmerz"],
        "candidates": [UMF_SCHMERZ, IONOTEKA_SCHMERZ, REPOST_SCHMERZ],
    }
    plan = plan_clip_set(policy, offsets, request)
    assert plan["status"] == "ready"
    clip = plan["clips"][0]
    assert clip["source_url"] == IONOTEKA_SCHMERZ["source_url"]
    assert clip["approved"] is False
    assert clip["duration_sec"] == 35
    assert clip["start_sec"] == 66
    assert clip["strategy_id"] == "hook_window_manual"
    assert clip["crop_preset"] == "crop_preset_ionoteka_widescreen"
    rejected_urls = {row["source_url"] for row in plan["rejected"]}
    assert UMF_SCHMERZ["source_url"] in rejected_urls
    fallback_urls = {row["source_url"] for row in clip["fallbacks"]}
    assert REPOST_SCHMERZ["source_url"] in fallback_urls
    fallback_scores = [row["score"] for row in clip["fallbacks"]]
    assert fallback_scores
    assert clip["score"] > max(fallback_scores)


def test_plan_uses_setlist_offset_for_save_your_life(policy, offsets):
    candidate = dict(JAM_FEST_FULL_SHOW)
    candidate.pop("song")
    request = {
        "id": "syl-full-show",
        "songs": ["Save Your Life"],
        "candidates": [candidate],
    }
    plan = plan_clip_set(policy, offsets, request)
    clip = plan["clips"][0]
    assert clip["start_sec"] == 665
    assert clip["strategy_id"] == "setlist_offset"
    assert clip["approved"] is False


IONOTEKA_UMF_IV_FULL = {
    "source_url": "https://vkvideo.ru/video-211531138_456239147",
    "title": "D.E.R.F. Underground Metal Fest IV (Ионотека, 2025-12-04, full live)",
    "description": "Official community full concert.",
    "views": 5000,
    "venue": "Ионотека",
    "date": "2025-12-04",
    "duration_sec": 7200,
    "width": 1920,
    "height": 1080,
    "full_show": True,
}


def test_unlabeled_full_show_does_not_cover_rotation_song_without_offset(policy, offsets):
    candidate = dict(IONOTEKA_UMF_IV_FULL)
    assert candidate.get("song") is None
    assert candidate_covers_song(policy, offsets, candidate, "Over'n'Over") is False
    assert candidate_covers_song(policy, offsets, candidate, "Vollständig") is True


def test_full_show_without_offset_needs_decision(policy, offsets):
    candidate = dict(JAM_FEST_FULL_SHOW)
    candidate["song"] = "Hideout"
    request = {"id": "missing-offset", "songs": ["Hideout"], "candidates": [candidate]}
    plan = plan_clip_set(policy, offsets, request)
    assert plan["status"] == "NEEDS_DECISION"
    assert plan["clips"][0]["needs_decision"] is True
    assert "setlist_offset" in plan["clips"][0]["decision_reason"]


def test_close_scores_with_different_mix_labels_need_decision(policy, offsets):
    mixed = dict(IONOTEKA_SCHMERZ)
    mixed["views"] = 980
    mixed["description"] = "Mixed by Viktor Levchenko"
    unknown = dict(IONOTEKA_SCHMERZ)
    unknown["source_url"] = "https://vkvideo.ru/video-211531138_456239124"
    unknown["title"] = "D.E.R.F. - Schmerz (24.08.2025, Money Honey)"
    unknown["description"] = "Hall camera."
    unknown["views"] = 1000
    unknown["date"] = "2025-08-24"
    unknown["venue"] = "Money Honey"
    request = {"id": "tie", "songs": ["Schmerz"], "candidates": [mixed, unknown]}
    plan = plan_clip_set(policy, offsets, request)
    assert plan["status"] == "NEEDS_DECISION"
    assert plan["clips"][0]["needs_decision"] is True


def test_blocked_event_in_top_quartile_needs_decision(policy, offsets):
    popular_blocked = dict(UMF_SCHMERZ)
    popular_blocked["views"] = 9000
    quieter = dict(IONOTEKA_SCHMERZ)
    quieter["views"] = 100
    request = {
        "id": "false-block",
        "songs": ["Schmerz"],
        "candidates": [popular_blocked, quieter],
    }
    plan = plan_clip_set(policy, offsets, request)
    assert plan["status"] == "NEEDS_DECISION"
    reasons = " ".join(clip.get("decision_reason", "") for clip in plan["clips"])
    reasons += " " + plan.get("decision_reason", "")
    assert "quartile" in reasons.lower()


def test_weekly_plan_does_not_repeat_a_song_within_28_days(policy, offsets):
    request = {
        "id": "weekly",
        "as_of": "2026-12-28",
        "songs": ["Schmerz", "You"],
        "candidates": [IONOTEKA_SCHMERZ, JAM_FEST_YOU],
        "published": [{"song": "Schmerz", "date": "2026-12-21"}],
    }
    plan = plan_clip_set(policy, offsets, request)
    songs = [clip["song"] for clip in plan["clips"] if not clip.get("skipped")]
    assert "Schmerz" not in songs
    assert "You" in songs


def test_plan_caps_one_clip_per_concert_date(policy, offsets):
    request = {
        "id": "same-night",
        "songs": ["Save Your Life", "You"],
        "candidates": [JAM_FEST_FULL_SHOW, JAM_FEST_YOU],
    }
    plan = plan_clip_set(policy, offsets, request)
    dates = [clip["date"] for clip in plan["clips"] if clip.get("source_url") and not clip.get("skipped")]
    assert dates.count("2025-10-26") == 1


def test_strategy_doc_explains_issue_96_choices():
    text = STRATEGY_DOC.read_text(encoding="utf-8")
    assert "Ionoteka" in text or "Ионотека" in text
    assert "Underground Metal Fest" in text
    assert "unmixed" in text.lower()
    assert "665" in text
    assert "Save Your Life" in text
    assert "NEEDS_DECISION" in text
    assert "approved: true" in text
    assert "Viktor Levchenko" in text


def test_cli_plan_writes_draft_manifest_without_approving(tmp_path):
    request_path = tmp_path / "candidates.yaml"
    output_path = tmp_path / "clip-set.yaml"
    request_path.write_text(
        yaml.safe_dump(
            {
                "id": "cli-plan",
                "songs": ["Save Your Life"],
                "candidates": [JAM_FEST_FULL_SHOW],
            }
        ),
        encoding="utf-8",
    )
    completed = subprocess.run(
        [
            sys.executable,
            str(PLANNER),
            "plan",
            "--policy",
            str(POLICY_PATH),
            "--offsets",
            str(OFFSETS_PATH),
            "--candidates",
            str(request_path),
            "--output",
            str(output_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    written = yaml.safe_load(output_path.read_text(encoding="utf-8"))
    assert written["clips"][0]["approved"] is False
    assert written["clips"][0]["start_sec"] == 665
    payload = json.loads(completed.stdout)
    assert payload["status"] == written["status"]


def test_max_age_days_drops_an_older_source(offsets, tmp_path):
    policy_data = yaml.safe_load(POLICY_PATH.read_text(encoding="utf-8"))
    policy_data["max_age_days"] = 30
    policy_path = tmp_path / "selection-policy.yaml"
    policy_path.write_text(yaml.safe_dump(policy_data), encoding="utf-8")
    policy = load_selection_policy(policy_path)
    request = {
        "id": "fresh-only",
        "as_of": "2026-12-21",
        "songs": ["Schmerz"],
        "candidates": [IONOTEKA_SCHMERZ],
    }
    plan = plan_clip_set(policy, offsets, request)
    assert plan["status"] == "NEEDS_DECISION"
    assert plan["clips"][0]["decision_reason"] == "no eligible source"


def test_duration_above_shorts_margin_is_rejected(policy, offsets):
    request = {
        "id": "too-long",
        "songs": ["Save Your Life"],
        "candidates": [JAM_FEST_FULL_SHOW],
        "duration_sec": 60,
    }
    with pytest.raises(ValueError, match="59"):
        plan_clip_set(policy, offsets, request)
