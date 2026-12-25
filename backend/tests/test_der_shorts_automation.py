"""Wave schedule, ledger, and propose-week automation (no ffmpeg)."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SHORT_CLIPS = REPO_ROOT / "brand" / "short-clips"
if str(SHORT_CLIPS) not in sys.path:
    sys.path.insert(0, str(SHORT_CLIPS))

from short_clips.clip_uid import clip_uid
from short_clips.render_set import _resolve_output_file_name
from short_clips.video_vf import instagram_square_file_name
from short_clips.ledger import load_ledger, merge_ledger, published_clip_uids
from short_clips.rejected import append_rejected, rejected_clip_uids
from short_clips.publish_schedule import build_week_schedule, resolve_schedule_path, tasks_for_date
from short_clips.propose_week import propose_week

SCHEDULE_CONFIG = SHORT_CLIPS / "publish-schedule.yaml"
POLICY = SHORT_CLIPS / "selection-policy.yaml"
OFFSETS = SHORT_CLIPS / "setlist-offsets.yaml"
SOURCES = SHORT_CLIPS / "sources.yaml"
LEDGER = SHORT_CLIPS / "ledger.jsonl"


def test_instagram_square_file_name_derives_from_vertical_basename():
    assert instagram_square_file_name("01-memory.mp4") == "01-memory-ig-square.mp4"


def test_render_set_rewrites_stale_output_file_name():
    clip = {
        "song": "Vollständig",
        "date": "2025-12-04",
        "output_file": "01-save-your-life-2024-10-27.mp4",
    }
    name, stale = _resolve_output_file_name(clip, 0)
    assert stale == "01-save-your-life-2024-10-27.mp4"
    assert name == "01-vollständig-2025-12-04.mp4"


def test_clip_uid_is_stable():
    uid = clip_uid("https://vkvideo.ru/video-211531138_456239141", 66, 35)
    assert uid == "1f8c5c00033a96ac"


def test_wave_schedule_same_day_all_platforms():
    config = yaml.safe_load(SCHEDULE_CONFIG.read_text(encoding="utf-8"))
    clip = {
        "song": "Schmerz",
        "source_url": "https://vkvideo.ru/video-211531138_456239999",
        "start_sec": 10,
        "duration_sec": 35,
        "output_file": "01-schmerz.mp4",
        "set_dir": "/tmp/set",
    }
    schedule = build_week_schedule(config, week_start=date(2026, 1, 1), days=1, daily_clips=[clip])
    tasks = schedule["tasks"]
    assert len(tasks) == 4
    anchor = "2026-01-01"
    for task in tasks:
        assert task["date"] == anchor


def test_resolve_schedule_path_prefers_daily(tmp_path: Path):
    daily = tmp_path / "schedule.daily.yaml"
    generated = tmp_path / "schedule.generated.yaml"
    generated.write_text("tasks: []\n", encoding="utf-8")
    daily.write_text(
        "tasks:\n- date: '2026-12-22'\n  platform: tiktok\n",
        encoding="utf-8",
    )
    path = resolve_schedule_path(tmp_path, date(2026, 12, 22))
    assert path == daily


def test_tasks_for_date_filters():
    schedule = {
        "tasks": [
            {"date": "2026-01-01", "platform": "tiktok"},
            {"date": "2026-01-02", "platform": "youtube"},
        ]
    }
    assert len(tasks_for_date(schedule, date(2026, 1, 1))) == 1


def test_ledger_merge_dedupes():
    a = [{"clip_uid": "abc", "platform": "tiktok", "url": "https://example.com/1"}]
    b = [{"clip_uid": "abc", "platform": "tiktok", "url": "https://example.com/1"}]
    merged = merge_ledger(a, b)
    assert len(merged) == 1


def test_seed_ledger_marks_issue96_tiktok_uids():
    rows = load_ledger(LEDGER)
    uids = published_clip_uids(rows, platform="tiktok")
    assert "1f8c5c00033a96ac" in uids
    assert "6ab19d08925368c6" in uids


def test_rejected_clip_uid_blocks_repeat(tmp_path: Path):
    path = tmp_path / "rejected-clips.jsonl"
    append_rejected(
        path,
        source_url="https://vkvideo.ru/video-211531138_456239156",
        start_sec=48,
        duration_sec=35,
        song="Memory",
        note="preview failed",
        on=date(2026, 12, 23),
    )
    assert "e47fa56f43b5207d" in rejected_clip_uids(path)


def test_propose_week_writes_schedule(tmp_path: Path):
    out = tmp_path / "schedule.yaml"
    empty_ledger = tmp_path / "ledger.jsonl"
    empty_ledger.write_text("", encoding="utf-8")
    summary = propose_week(
        policy_path=POLICY,
        offsets_path=OFFSETS,
        sources_path=SOURCES,
        ledger_path=empty_ledger,
        schedule_config_path=SCHEDULE_CONFIG,
        output_schedule_path=out,
        week_start=date(2026, 6, 1),
        days=2,
    )
    assert out.is_file()
    schedule = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert schedule["week_start"] == "2026-06-01"
    assert summary["status"] in {"ready", "NEEDS_DECISION", "empty"}