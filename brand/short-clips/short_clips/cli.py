"""Command-line entry for ``short-clips`` automation."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import yaml

from short_clips.ledger import (
    append_ledger,
    ledger_rows_for_publish_log,
    load_ledger,
    merge_ledger,
    save_ledger,
)
from short_clips.offsets import load_setlist_offsets
from short_clips.plan import plan_clip_set
from short_clips.policy import load_selection_policy
from short_clips.catalog import build_catalog, resolve_candidates, write_generated_sources
from short_clips.preview_daily import preview_daily as build_preview_daily
from short_clips.policy import load_selection_policy
from short_clips.propose_daily import propose_daily
from short_clips.propose_week import propose_week
from short_clips.publish_schedule import resolve_schedule_path
from short_clips.publish_today import publish_today
from short_clips.render_set import render_clip_set

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POLICY = PACKAGE_ROOT / "selection-policy.yaml"
DEFAULT_OFFSETS = PACKAGE_ROOT / "setlist-offsets.yaml"
DEFAULT_SOURCES = PACKAGE_ROOT / "sources.yaml"
DEFAULT_LEDGER = PACKAGE_ROOT / "ledger.jsonl"
DEFAULT_SCHEDULE_CONFIG = PACKAGE_ROOT / "publish-schedule.yaml"
DEFAULT_SCHEDULE_OUT = PACKAGE_ROOT / "schedule.generated.yaml"


def build_parser() -> argparse.ArgumentParser:
    """Return the ``short-clips`` argument parser."""
    parser = argparse.ArgumentParser(prog="short-clips")
    commands = parser.add_subparsers(dest="command", required=True)

    plan = commands.add_parser("plan", help="Draft a clip set from the selection policy.")
    plan.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    plan.add_argument("--offsets", type=Path, default=DEFAULT_OFFSETS)
    plan.add_argument("--candidates", type=Path, required=True)
    plan.add_argument("--output", type=Path, required=True)

    sync = commands.add_parser(
        "sync-catalog",
        help="Refresh candidates from derfband.com gallery (ranked by policy + recency).",
    )
    sync.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    sync.add_argument("--sources", type=Path, default=DEFAULT_SOURCES)
    sync.add_argument("--force", action="store_true")

    preview = commands.add_parser(
        "preview-daily",
        help="Download if needed, render listen + vertical previews, return paths.",
    )
    preview.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    preview.add_argument("--offsets", type=Path, default=DEFAULT_OFFSETS)
    preview.add_argument("--sources", type=Path, default=DEFAULT_SOURCES)
    preview.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    preview.add_argument("--media-root", type=Path, default=Path("/tmp/derf-media/vk"))
    preview.add_argument("--output-dir", type=Path, required=True)
    preview.add_argument("--date", type=date.fromisoformat, default=date.today())

    daily = commands.add_parser("propose-daily", help="Pick today's best unpublished short + SEO package.")
    daily.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    daily.add_argument("--offsets", type=Path, default=DEFAULT_OFFSETS)
    daily.add_argument("--sources", type=Path, default=DEFAULT_SOURCES)
    daily.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    daily.add_argument("--schedule-config", type=Path, default=DEFAULT_SCHEDULE_CONFIG)
    daily.add_argument("--date", type=date.fromisoformat, default=date.today())

    week = commands.add_parser("propose-week", help="Plan seven anchor days and write wave schedule.")
    week.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    week.add_argument("--offsets", type=Path, default=DEFAULT_OFFSETS)
    week.add_argument("--sources", type=Path, default=DEFAULT_SOURCES)
    week.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    week.add_argument("--schedule-config", type=Path, default=DEFAULT_SCHEDULE_CONFIG)
    week.add_argument("--output", type=Path, default=DEFAULT_SCHEDULE_OUT)
    week.add_argument("--week-start", type=date.fromisoformat, default=date.today())

    render = commands.add_parser("render-set", help="Render approved rows to out/*.mp4 with ffmpeg.")
    render.add_argument("--plan", type=Path, required=True)
    render.add_argument("--output-dir", type=Path, required=True)
    render.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    render.add_argument("--media-root", type=Path)
    render.add_argument("--dry-run", action="store_true")

    today = commands.add_parser("publish-today", help="Run or preview uploads due on one date.")
    today.add_argument(
        "--schedule",
        type=Path,
        default=None,
        help="Wave schedule YAML (default: schedule.daily.yaml or schedule.generated.yaml with tasks for --date)",
    )
    today.add_argument("--date", type=date.fromisoformat, default=date.today())
    today.add_argument("--repo-root", type=Path, default=PACKAGE_ROOT.parents[1])
    today.add_argument("--confirm", action="store_true")

    sync = commands.add_parser("sync-ledger", help="Append publish-log.jsonl rows into ledger.jsonl.")
    sync.add_argument("--set-dir", type=Path, action="append", required=True)
    sync.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)

    return parser


def load_request(path: Path) -> dict:
    """Read a candidate request from YAML or JSON."""
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        payload = json.loads(text)
    else:
        payload = yaml.safe_load(text)
    if not isinstance(payload, dict):
        raise ValueError("candidate request must be a mapping")
    return payload


def run_plan(policy_path: Path, offsets_path: Path, candidates_path: Path, output_path: Path) -> dict:
    """Write a draft clip-set and return the plan mapping."""
    policy = load_selection_policy(policy_path)
    offsets = load_setlist_offsets(offsets_path)
    plan = plan_clip_set(policy, offsets, load_request(candidates_path))
    output_path.write_text(yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return plan


def run_sync_ledger(set_dirs: list[Path], ledger_path: Path) -> dict:
    """Merge publish logs from each set directory into the global ledger."""
    existing = load_ledger(ledger_path)
    incoming: list[dict] = []
    for set_dir in set_dirs:
        incoming.extend(ledger_rows_for_publish_log(set_dir))
    merged = merge_ledger(existing, incoming)
    save_ledger(ledger_path, merged)
    return {"appended": len(merged) - len(existing), "total": len(merged)}


def main(argv: list[str] | None = None) -> int:
    """Run the CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            plan = run_plan(args.policy, args.offsets, args.candidates, args.output)
            print(json.dumps({"status": plan["status"], "id": plan["id"]}, ensure_ascii=False))
            return 2 if plan["status"] == "NEEDS_DECISION" else 0
        if args.command == "sync-catalog":
            policy = load_selection_policy(args.policy)
            package_root = args.sources.parent
            if args.force:
                catalog = build_catalog(policy)
                cache = package_root / ".cache" / "catalog.json"
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
            else:
                resolved = resolve_candidates(package_root, sources_path=args.sources, policy_path=args.policy)
                catalog = resolved.get("catalog")
            if not catalog:
                print("catalog sync failed", file=sys.stderr)
                return 1
            yaml_path = write_generated_sources(package_root, catalog)
            from short_clips.plan import distinct_eligible_song_keys

            eligible_song_count = len(
                distinct_eligible_song_keys(
                    list(catalog.get("candidates") or ()),
                    policy,
                )
            )
            if policy.repeat_song_days != eligible_song_count:
                print(
                    f"repeat_song_days ({policy.repeat_song_days}) != eligible_song_count "
                    f"({eligible_song_count}); update selection-policy.yaml",
                    file=sys.stderr,
                )
            print(
                json.dumps(
                    {
                        "status": "synced",
                        "candidate_count": catalog.get("candidate_count"),
                        "eligible_song_count": eligible_song_count,
                        "repeat_song_days": policy.repeat_song_days,
                        "rotation_top": (catalog.get("rotation") or [])[:10],
                        "sources_generated": str(yaml_path),
                    },
                    ensure_ascii=False,
                )
            )
            return 0
        if args.command == "preview-daily":
            summary = build_preview_daily(
                package_root=DEFAULT_POLICY.parent,
                media_root=args.media_root,
                output_dir=args.output_dir,
                on=args.date,
            )
            print(json.dumps(summary, ensure_ascii=False, default=str))
            return 0 if summary.get("status") == "ready" else 2
        if args.command == "propose-daily":
            summary = propose_daily(
                policy_path=args.policy,
                offsets_path=args.offsets,
                sources_path=args.sources,
                ledger_path=args.ledger,
                schedule_config_path=args.schedule_config,
                on=args.date,
            )
            print(json.dumps(summary, ensure_ascii=False, default=str))
            return 2 if summary["status"] in {"NEEDS_DECISION", "empty"} or not summary.get("clip") else 0
        if args.command == "propose-week":
            summary = propose_week(
                policy_path=args.policy,
                offsets_path=args.offsets,
                sources_path=args.sources,
                ledger_path=args.ledger,
                schedule_config_path=args.schedule_config,
                output_schedule_path=args.output,
                week_start=args.week_start,
            )
            print(json.dumps(summary, ensure_ascii=False, default=str))
            return 2 if summary["status"] in {"NEEDS_DECISION", "empty"} else 0
        if args.command == "render-set":
            summary = render_clip_set(
                args.plan,
                args.output_dir,
                policy_path=args.policy,
                media_root=args.media_root,
                dry_run=args.dry_run,
            )
            print(json.dumps(summary, ensure_ascii=False))
            return 2 if summary.get("missing_sources") else 0
        if args.command == "publish-today":
            schedule_path = args.schedule or resolve_schedule_path(PACKAGE_ROOT, args.date)
            summary = publish_today(
                schedule_path=schedule_path,
                on=args.date,
                repo_root=args.repo_root,
                confirm=args.confirm,
            )
            summary["schedule_path"] = str(schedule_path)
            print(json.dumps(summary, ensure_ascii=False, default=str))
            return 0
        if args.command == "sync-ledger":
            summary = run_sync_ledger(args.set_dir, args.ledger)
            print(json.dumps(summary, ensure_ascii=False))
            return 0
        parser.error(f"unknown command {args.command}")
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())