"""Load upload-short secrets from the operator home directory (never commit)."""

from __future__ import annotations

import json
import os
from pathlib import Path

DERF_CONFIG = Path.home() / ".config" / "derf"
UPLOAD_ENV_FILE = DERF_CONFIG / "upload-short.env"
DEFAULT_TIKTOK_TOKEN_FILE = DERF_CONFIG / "tiktok-token.json"
YUTU_CLIENT = Path.home() / ".config" / "yutu" / "client_secret.json"
YUTU_TOKEN = Path.home() / ".config" / "yutu" / "youtube.token.json"


def load_upload_short_env() -> list[str]:
    """Apply secrets to ``os.environ``. Returns human-readable source notes (no values)."""
    notes: list[str] = []
    DERF_CONFIG.mkdir(parents=True, exist_ok=True)
    if UPLOAD_ENV_FILE.is_file():
        _load_dotenv(UPLOAD_ENV_FILE)
        notes.append(f"sourced {UPLOAD_ENV_FILE}")
    _apply_yutu_youtube()
    if notes == [f"sourced {UPLOAD_ENV_FILE}"]:
        pass
    elif _yutu_youtube_ready():
        notes.append("youtube from ~/.config/yutu/")
    if not os.environ.get("TIKTOK_TOKEN_FILE"):
        os.environ["TIKTOK_TOKEN_FILE"] = str(DEFAULT_TIKTOK_TOKEN_FILE)
    return notes


def _load_dotenv(path: Path) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        name, value = stripped.split("=", 1)
        name = name.strip()
        value = value.strip().strip('"').strip("'")
        value = os.path.expandvars(value)
        if name:
            os.environ[name] = value


def _yutu_youtube_ready() -> bool:
    return YUTU_CLIENT.is_file() and YUTU_TOKEN.is_file()


def _apply_yutu_youtube() -> None:
    if os.environ.get("YOUTUBE_REFRESH_TOKEN") and os.environ.get("YOUTUBE_CLIENT_ID"):
        return
    if not _yutu_youtube_ready():
        return
    try:
        installed = json.loads(YUTU_CLIENT.read_text(encoding="utf-8")).get("installed") or {}
        token = json.loads(YUTU_TOKEN.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, AttributeError):
        return
    refresh = str(token.get("refresh_token") or "").strip()
    client_id = str(installed.get("client_id") or "").strip()
    client_secret = str(installed.get("client_secret") or "").strip()
    if refresh and not os.environ.get("YOUTUBE_REFRESH_TOKEN"):
        os.environ["YOUTUBE_REFRESH_TOKEN"] = refresh
    if client_id and not os.environ.get("YOUTUBE_CLIENT_ID"):
        os.environ["YOUTUBE_CLIENT_ID"] = client_id
    if client_secret and not os.environ.get("YOUTUBE_CLIENT_SECRET"):
        os.environ["YOUTUBE_CLIENT_SECRET"] = client_secret


def missing_for_platform(platform: str) -> list[str]:
    """Return unset secret names required for one platform."""
    names: tuple[str, ...]
    if platform == "youtube":
        names = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    elif platform == "tiktok":
        names = ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET")
    elif platform == "vk":
        names = ("VK_UPLOAD_TOKEN",)
    elif platform == "instagram":
        names = ("INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_USER_ID")
    else:
        return []
    missing = [name for name in names if not (os.environ.get(name) or "").strip()]
    if platform == "tiktok" and not missing:
        refresh = (os.environ.get("TIKTOK_REFRESH_TOKEN") or "").strip()
        token_file = Path(os.environ.get("TIKTOK_TOKEN_FILE") or "")
        if not refresh and not (token_file.is_file() and token_file.stat().st_size > 2):
            missing.append("TIKTOK_REFRESH_TOKEN or TIKTOK_TOKEN_FILE")
    return missing