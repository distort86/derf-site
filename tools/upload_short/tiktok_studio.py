"""Publish one MP4 through TikTok Studio in Safari (no Direct Post scope)."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from upload_short.caption import Caption
from upload_short.errors import UploadError
from upload_short.result import UploadResult

STUDIO_UPLOAD_URL = "https://www.tiktok.com/tiktokstudio/upload"


def publish_via_studio(
    file_path: Path,
    caption: Caption,
    *,
    applescript_timeout_sec: float = 180.0,
) -> UploadResult:
    """Upload ``file_path`` using TikTok Studio in Safari (cliclick + Go to Folder).

    Does not change system proxy, VPN, or OS network settings.

    Args:
        file_path: Local vertical MP4.
        caption: TikTok description text.
        applescript_timeout_sec: Unused; kept for test compatibility.

    Returns:
        Placeholder result until a public video id is scraped from the profile.

    Raises:
        UploadError: Safari automation failed.
    """
    del applescript_timeout_sec
    video = Path(file_path).expanduser().resolve()
    if not video.is_file():
        raise UploadError(f"video not found: {video}")
    body = caption.social_caption.strip()
    if not body:
        raise UploadError("empty TikTok caption")

    shell_script = Path(__file__).resolve().parent / "tiktok_studio_safari.sh"
    if shell_script.is_file():
        completed = subprocess.run(
            ["bash", str(shell_script), str(video), body],
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode == 0:
            return UploadResult(
                id="studio-pending",
                url="https://www.tiktok.com/@derfmusic",
            )
        detail = (completed.stderr or completed.stdout or "").strip()
        raise UploadError(detail or "TikTok Studio shell automation failed")

    subprocess.run(["pbcopy"], input=body.encode("utf-8"), check=True)
    script = _applescript_upload(video, 180)
    completed = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise UploadError(
            (completed.stderr or completed.stdout or "TikTok Studio AppleScript failed").strip()
        )
    return UploadResult(
        id="studio-pending",
        url="https://www.tiktok.com/@derfmusic",
    )


def _applescript_upload(video: Path, wait_sec: int) -> str:
    posix = str(video).replace("\\", "\\\\").replace('"', '\\"')
    return f'''
tell application "Safari"
  activate
  if (count of windows) = 0 then make new document
  set URL of current tab of front window to "{STUDIO_UPLOAD_URL}"
end tell
delay 4
tell application "System Events"
  tell process "Safari"
    set frontmost to true
    delay 1
    try
      click button "Select video" of group 1 of group 1 of group 1 of UI element 1 of scroll area 1 of group 1 of group 1 of group 1 of tab group 1 of splitter group 1 of group 1 of window 1
    on error
      try
        click button "Select videos" of front window
      end try
    end try
  end tell
end tell
delay 1
tell application "System Events"
  keystroke "g" using {{command down, shift down}}
  delay 0.6
  keystroke "{posix}"
  keystroke return
  delay 0.4
  keystroke return
end tell
delay {wait_sec}
tell application "System Events"
  tell process "Safari"
    set frontmost to true
  end tell
  keystroke "v" using command down
  delay 0.8
end tell
return "ok"
'''


def main(argv: list[str] | None = None) -> int:
    """CLI: ``python -m upload_short.tiktok_studio VIDEO CAPTION.json``."""
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 2:
        print("usage: tiktok_studio.py VIDEO.json CAPTION.json", file=sys.stderr)
        return 2
    video = Path(args[0])
    cap_path = Path(args[1])
    payload = json.loads(cap_path.read_text(encoding="utf-8"))
    caption = Caption(
        title=str(payload.get("title") or ""),
        description=str(payload.get("description") or payload.get("platforms", {}).get("tiktok", {}).get("description") or ""),
        full_video=str(payload.get("full_video") or ""),
    )
    result = publish_via_studio(video, caption)
    print(json.dumps({"id": result.id, "url": result.url, "via": "tiktok_studio_safari"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())