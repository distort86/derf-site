"""Read a fresh VK user access_token from a background Safari tab and sync upload env."""

from __future__ import annotations

import os

from upload_short.host_env import UPLOAD_ENV_FILE
from upload_short.safari_js import run_safari_js

_TOKEN_JS = r"""
(function () {
  var html = document.documentElement.innerHTML;
  var m = html.match(/access_token["']?\s*[:=]\s*["'](vk1\.a\.[^"']+)/);
  return m ? m[1] : "";
})()
"""


def read_vk_user_token_from_safari(*, reload: bool = False) -> str:
    if reload:
        run_safari_js("location.reload(); 'ok';", "vk")
        import time

        time.sleep(4)
    token = run_safari_js(_TOKEN_JS, "vk")
    if not token.startswith("vk1.a."):
        raise RuntimeError("no user access_token in background Safari VK tab")
    return token


def sync_vk_upload_token_to_env(token: str) -> None:
    value = token.strip()
    if not value.startswith("vk1.a."):
        raise ValueError("refusing to store a non-user VK token")
    path = UPLOAD_ENV_FILE
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    out: list[str] = []
    replaced = False
    for line in lines:
        if line.startswith("VK_UPLOAD_TOKEN="):
            out.append(f"VK_UPLOAD_TOKEN={value}")
            replaced = True
        else:
            out.append(line)
    if not replaced:
        out.append(f"VK_UPLOAD_TOKEN={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    path.chmod(0o600)
    os.environ["VK_UPLOAD_TOKEN"] = value
