"""Execute publish tasks due on one calendar day."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any, Mapping

import yaml

from short_clips.publish_schedule import load_publish_schedule, tasks_for_date


class PublishTodayError(RuntimeError):
    """A scheduled publish could not run."""


def load_schedule(path: Path) -> dict[str, Any]:
    """Read a generated schedule YAML."""
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise PublishTodayError("schedule file must be a mapping")
    return payload


def publish_today(
    *,
    schedule_path: Path,
    on: date,
    repo_root: Path,
    confirm: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Preview or run uploads for tasks on ``on``.

    Args:
        schedule_path: Generated week schedule.
        on: Calendar date to execute.
        repo_root: Repository root (for ``python3 -m tools.short_clips``).
        confirm: When true, pass ``--confirm`` to the publish CLI.
        dry_run: Force upload-short dry-run even when ``confirm`` is true.

    Returns:
        JSON-serialisable summary.
    """
    schedule = load_schedule(schedule_path)
    tasks = tasks_for_date(schedule, on)
    results: list[dict[str, Any]] = []
    for task in tasks:
        results.append(_run_task(task, repo_root=repo_root, confirm=confirm, dry_run=dry_run))
    return {
        "date": on.isoformat(),
        "schedule_path": str(schedule_path),
        "task_count": len(tasks),
        "confirm": confirm,
        "dry_run": dry_run,
        "results": results,
    }


def _run_task(
    task: Mapping[str, Any],
    *,
    repo_root: Path,
    confirm: bool,
    dry_run: bool,
) -> dict[str, Any]:
    set_dir = Path(str(task.get("set_dir") or ""))
    file_name = str(task.get("file") or "")
    platform = str(task.get("platform") or "")
    if not set_dir.is_dir():
        return {
            "status": "skipped",
            "reason": f"set_dir missing: {set_dir}",
            "platform": platform,
            "file": file_name,
        }
    video = set_dir / "out" / file_name
    if not video.is_file():
        return {
            "status": "skipped",
            "reason": f"mp4 missing: {video}",
            "platform": platform,
            "file": file_name,
        }
    command = [
        sys.executable,
        "-m",
        "tools.short_clips",
        "publish",
        "--set-dir",
        str(set_dir),
        "--platform",
        platform,
        "--file",
        file_name,
    ]
    if dry_run:
        pass
    elif confirm:
        command.append("--confirm")
    completed = subprocess.run(
        command,
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return {
            "status": "error",
            "platform": platform,
            "file": file_name,
            "stderr": completed.stderr.strip(),
        }
    try:
        payload = json.loads(completed.stdout.strip() or "{}")
    except json.JSONDecodeError:
        payload = {"raw": completed.stdout.strip()}
    return {"status": "ok", "platform": platform, "file": file_name, "result": payload}