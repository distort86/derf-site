"""Call the issue #232 upload-short CLI. This module does not speak platform HTTP."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Callable, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_UPLOAD_CLI = REPO_ROOT / "tools" / "upload-short"

if str(REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tools"))
try:
    from upload_short.host_env import load_upload_short_env

    load_upload_short_env()
except ImportError:
    pass
Uploader = Callable[[str, Path, dict[str, str]], dict[str, str]]


class UploadError(RuntimeError):
    """The platform upload CLI is missing or returned an unusable result."""


def default_upload_command() -> list[str]:
    """Return the argv prefix that runs the repository upload-short CLI."""
    if DEFAULT_UPLOAD_CLI.is_file():
        return [str(DEFAULT_UPLOAD_CLI)]
    return [sys.executable, "-m", "upload_short"]


def upload_short(
    platform: str,
    file_path: Path | str,
    caption: dict[str, str],
    command: Sequence[str] | None = None,
) -> dict[str, str]:
    """Upload one clip through ``upload-short`` and return ``url`` and ``id``.

    Args:
        platform: One of youtube, vk, instagram, tiktok.
        file_path: Rendered MP4 path.
        caption: Mapping with title, description, and full_video.
        command: Optional argv prefix. Defaults to the repository CLI.

    Returns:
        The JSON object printed by the upload CLI.

    Raises:
        UploadError: The CLI is missing, exits non-zero, or omits url.
    """
    video = Path(file_path)
    argv_prefix = list(command) if command is not None else default_upload_command()
    if command is None and not DEFAULT_UPLOAD_CLI.is_file():
        raise UploadError("upload-short is missing; install the issue #232 CLI")
    argv = [
        *argv_prefix,
        "--platform",
        platform,
        "--file",
        str(video),
        "--caption",
        json.dumps(caption, ensure_ascii=False),
    ]
    try:
        completed = subprocess.run(argv, check=False, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise UploadError("upload-short is missing; install the issue #232 CLI") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise UploadError(detail or f"upload-short exited {completed.returncode}")
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise UploadError("upload-short did not print JSON") from exc
    url = str(payload.get("url") or "").strip()
    if not url:
        raise UploadError("upload-short returned no url")
    return {"url": url, "id": str(payload.get("id") or "")}
