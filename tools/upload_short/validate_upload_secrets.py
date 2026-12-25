#!/usr/bin/env python3
"""Probe upload-short secrets (no values printed). Exit 1 when live upload would fail."""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_TOOLS = _SCRIPT_DIR.parent
sys.path = [p for p in sys.path if Path(p).resolve() != _SCRIPT_DIR]
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))

import httpx

from upload_short.host_env import load_upload_short_env, missing_for_platform, UPLOAD_ENV_FILE


def _vk_token_kind(token: str) -> str:
    if not token:
        return "missing"
    r = httpx.get(
        "https://api.vk.com/method/account.getAppPermissions",
        params={"access_token": token, "v": "5.199"},
        timeout=20,
    ).json()
    err = r.get("error") or {}
    if err.get("error_code") == 27:
        return "community_group_token"
    if err:
        return f"error_{err.get('error_code')}"
    r2 = httpx.get(
        "https://api.vk.com/method/shortVideo.create",
        params={
            "access_token": token,
            "v": "5.199",
            "group_id": 211531138,
            "file_size": 1000,
            "description": "probe",
            "wallpost": 0,
        },
        timeout=20,
    ).json()
    err2 = r2.get("error") or {}
    if err2.get("error_code") == 27:
        return "community_group_token"
    if err2:
        return f"shortVideo_blocked_{err2.get('error_code')}"
    return "clips_ok"


def _sync_instagram_from_mcp_env() -> list[str]:
  """Copy IG_ACCESS_TOKEN → INSTAGRAM_* in upload-short.env when MCP login succeeded."""
  notes: list[str] = []
  mcp_env = Path.home() / ".config" / "instagram-mcp-ai" / ".env"
  if not mcp_env.is_file():
    return notes
  ig_token = ""
  ig_user = ""
  for line in mcp_env.read_text(encoding="utf-8").splitlines():
    s = line.strip()
    if s.startswith("IG_ACCESS_TOKEN="):
      ig_token = s.split("=", 1)[1].strip().strip('"').strip("'")
    if s.startswith("IG_ACCOUNT_ID=") or s.startswith("IG_USER_ID="):
      ig_user = s.split("=", 1)[1].strip().strip('"').strip("'")
  if not ig_token:
    return notes
  if not UPLOAD_ENV_FILE.is_file():
    return notes
  lines = UPLOAD_ENV_FILE.read_text(encoding="utf-8").splitlines()
  out: list[str] = []
  saw_ig_tok = saw_ig_uid = False
  for line in lines:
    if line.startswith("INSTAGRAM_ACCESS_TOKEN="):
      out.append(f"INSTAGRAM_ACCESS_TOKEN={ig_token}")
      saw_ig_tok = True
    elif line.startswith("INSTAGRAM_USER_ID="):
      out.append(f"INSTAGRAM_USER_ID={ig_user or line.split('=', 1)[1]}")
      saw_ig_uid = True
    else:
      out.append(line)
  if not saw_ig_tok:
    out.append(f"INSTAGRAM_ACCESS_TOKEN={ig_token}")
  if not saw_ig_uid and ig_user:
    out.append(f"INSTAGRAM_USER_ID={ig_user}")
  UPLOAD_ENV_FILE.write_text("\n".join(out) + "\n", encoding="utf-8")
  UPLOAD_ENV_FILE.chmod(0o600)
  notes.append("synced Instagram token from ~/.config/instagram-mcp-ai/.env → upload-short.env")
  return notes


def main() -> int:
  load_upload_short_env()
  notes = _sync_instagram_from_mcp_env()
  for n in notes:
    print(n)
  import os

  print(f"env: {UPLOAD_ENV_FILE}")
  for platform in ("youtube", "tiktok", "vk", "instagram"):
    miss = missing_for_platform(platform)
    if miss:
      print(f"{platform}: missing {', '.join(miss)}")
    else:
      print(f"{platform}: secrets present")
  vk = (os.environ.get("VK_UPLOAD_TOKEN") or "").strip()
  kind = _vk_token_kind(vk)
  refresh_kinds = {"community_group_token"} | {
    k for k in (kind,) if k.startswith("error_") or k.startswith("shortVideo_blocked_")
  }
  if kind in refresh_kinds or kind not in ("clips_ok", "missing"):
    try:
      from upload_short.vk_safari_token import read_vk_user_token_from_safari, sync_vk_upload_token_to_env

      sync_vk_upload_token_to_env(read_vk_user_token_from_safari(reload=True))
      vk = (os.environ.get("VK_UPLOAD_TOKEN") or "").strip()
      kind = _vk_token_kind(vk)
      notes.append("refreshed VK_UPLOAD_TOKEN from Safari vk.ru/derfmusic tab")
    except Exception as exc:
      print(f"vk safari refresh failed: {exc}", file=sys.stderr)
  print(f"vk token kind: {kind}")
  if kind == "community_group_token":
    print(
      "vk fix: replace VK_UPLOAD_TOKEN with a USER access token of a community "
      "admin (scopes video, groups, offline). Community keys from vk.ru/group → "
      "Работа с API do not work for shortVideo.*.",
      file=sys.stderr,
    )
    return 1
  if kind not in ("clips_ok", "missing"):
    print(f"vk warning: {kind}", file=sys.stderr)
  ig_miss = missing_for_platform("instagram")
  if ig_miss:
    print(
      "instagram fix: IG_ENV_FILE=~/.config/instagram-mcp-ai/.env "
      "npx -y instagram-mcp-ai@0.8.0 login --path ig "
      "(Meta redirect http://127.0.0.1:8723/callback), then re-run this script.",
      file=sys.stderr,
    )
    return 1 if ig_miss else 0
  return 0 if kind in ("clips_ok", "missing") else 1


if __name__ == "__main__":
  raise SystemExit(main())