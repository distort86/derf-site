"""Named environment secrets used by the upload clients."""

from __future__ import annotations

import json
import os
from pathlib import Path

from upload_short.errors import UploadError

YOUTUBE_SECRETS = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
VK_SECRETS = ("VK_UPLOAD_TOKEN",)
INSTAGRAM_SECRETS = ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID")
VK_GROUP_ID_DEFAULT = "211531138"


def require_secrets(names: tuple[str, ...]) -> dict[str, str]:
    """Return the named secrets from the environment.

    Args:
        names: Environment variable names.

    Returns:
        Mapping of name to secret value.

    Raises:
        UploadError: One or more names are unset or empty.
    """
    values = {name: (os.environ.get(name) or "").strip() for name in names}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise UploadError(f"missing secrets: {', '.join(missing)}")
    return values


def vk_group_id() -> int:
    """Return the VK community id, defaulting to the D.E.R.F. community."""
    raw = (os.environ.get("VK_GROUP_ID") or VK_GROUP_ID_DEFAULT).strip()
    try:
        return int(raw)
    except ValueError as exc:
        raise UploadError("VK_GROUP_ID must be an integer") from exc


def tiktok_refresh_token() -> str:
    """Return the TikTok refresh token from the token file or the environment.

    Returns:
        The refresh token.

    Raises:
        UploadError: Neither the token file nor ``TIKTOK_REFRESH_TOKEN`` holds a token.
    """
    stored = _read_tiktok_token_file()
    if stored:
        return stored
    return require_secrets(("TIKTOK_REFRESH_TOKEN",))["TIKTOK_REFRESH_TOKEN"]


def store_tiktok_refresh_token(refresh_token: str) -> None:
    """Write a rotated TikTok refresh token when ``TIKTOK_TOKEN_FILE`` is set.

    Args:
        refresh_token: The refresh token returned by the latest TikTok refresh.

    Raises:
        UploadError: The token file cannot be written.
    """
    path = _tiktok_token_file()
    if path is None or not refresh_token:
        return
    try:
        path.write_text(json.dumps({"refresh_token": refresh_token}), encoding="utf-8")
        path.chmod(0o600)
    except OSError as exc:
        raise UploadError(f"cannot write TikTok token file: {path}") from exc


def _tiktok_token_file() -> Path | None:
    raw = (os.environ.get("TIKTOK_TOKEN_FILE") or "").strip()
    return Path(raw) if raw else None


def _read_tiktok_token_file() -> str:
    path = _tiktok_token_file()
    if path is None or not path.is_file():
        return ""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UploadError(f"TikTok token file is unreadable: {path}") from exc
    if not isinstance(payload, dict):
        raise UploadError(f"TikTok token file is unreadable: {path}")
    return str(payload.get("refresh_token") or "").strip()
