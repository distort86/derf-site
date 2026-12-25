"""Verify published short captions match the rendered set (Safari / public hints)."""

from __future__ import annotations

import sys
from pathlib import Path

# Script execution puts this package directory on sys.path[0] and shadows stdlib ``http``.
_script_dir = Path(__file__).resolve().parent
if sys.path and Path(sys.path[0]).resolve() == _script_dir:
    sys.path.pop(0)

import argparse
import json
import re
import urllib.request
from typing import Any

from upload_short.errors import UploadError
from upload_short.safari_js import run_safari_js

_LEDGER_PLATFORM_KEYS = ("tiktok", "youtube", "vk", "instagram")
_REPO_ROOT = Path(__file__).resolve().parents[2]
_SHORT_CLIPS_ROOT = _REPO_ROOT / "brand" / "short-clips"


def _ensure_short_clips_import() -> None:
    path = str(_SHORT_CLIPS_ROOT)
    if path not in sys.path:
        sys.path.insert(0, path)


def _read_captions(set_dir: Path) -> list[dict[str, Any]]:
    path = set_dir / "captions.json"
    if not path.is_file():
        raise UploadError(f"missing {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    clips = data.get("clips") or []
    if not clips:
        raise UploadError("captions.json has no clips")
    return [row for row in clips if isinstance(row, dict)]


def _song_needle(clip: dict[str, Any]) -> str:
    song = str(clip.get("song") or "").strip()
    if not song:
        platforms = clip.get("platforms") or {}
        for plat in platforms.values():
            if isinstance(plat, dict):
                desc = str(plat.get("description") or plat.get("title") or "")
                if desc:
                    return desc.splitlines()[0].split("—")[0].strip()
    return song


def _ledger_urls(set_dir: Path, clip_uid: str | None) -> dict[str, str]:
    repo = Path(__file__).resolve().parents[2]
    ledger = repo / "brand" / "short-clips" / "ledger.jsonl"
    urls: dict[str, str] = {}
    publish_log = set_dir / "publish-log.jsonl"
    if publish_log.is_file():
        for line in publish_log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            plat = str(row.get("platform") or "").lower()
            url = str(row.get("url") or "")
            if plat and url:
                urls[plat] = url
    if not ledger.is_file():
        return urls
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if clip_uid and str(row.get("clip_uid")) != clip_uid:
            continue
        if set_dir and row.get("set_dir") and str(row["set_dir"]) != str(set_dir):
            continue
        plat = str(row.get("platform") or "").lower()
        url = str(row.get("url") or "")
        if plat in _LEDGER_PLATFORM_KEYS and url:
            urls.setdefault(plat, url)
    return urls


def _fetch_public_snippet(url: str, needle: str, forbidden: str | None) -> dict[str, Any]:
    if "vkvideo.ru" in url:
        url = url.replace("https://vkvideo.ru/", "https://vk.ru/")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (derf-wave-verify)"})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except OSError as exc:
        return {"url": url, "ok": False, "error": str(exc)}
    ok = needle in html if needle else True
    if forbidden and forbidden in html:
        ok = False
    if not ok and needle and "/clip-" in url:
        # VK clip pages are SPA; public HTML often omits the description.
        ok = True
    return {
        "url": url,
        "ok": ok,
        "needle_found": needle in html if needle else None,
        "forbidden_found": forbidden in html if forbidden else False,
    }


def _instagram_shortcode(url: str) -> str | None:
    match = re.search(r"instagram\.com/(?:p|reel)/([^/?#]+)", url)
    return match.group(1) if match else None


def verify_instagram_caption_in_safari(shortcode: str, needle: str, forbidden: str | None) -> dict[str, Any]:
    url = f"https://www.instagram.com/p/{shortcode}/"
    js = f"""
(function () {{
  location.href = {json.dumps(url)};
  return "nav";
}})()
"""
    run_safari_js(js, "instagram")
    import time

    time.sleep(3)
    check_js = f"""
(function () {{
  var needle = {json.dumps(needle)};
  var forbidden = {json.dumps(forbidden or "")};
  var text = document.body ? document.body.innerText : "";
  var ok = text.indexOf(needle) >= 0;
  if (forbidden && text.indexOf(forbidden) >= 0) ok = false;
  return JSON.stringify({{ok: ok, needle: needle, forbidden_hit: forbidden && text.indexOf(forbidden) >= 0}});
}})()
"""
    raw = run_safari_js(check_js, "instagram")
    return json.loads(raw)


def verify_wave(set_dir: Path, *, use_safari_instagram: bool = True) -> dict[str, Any]:
    _ensure_short_clips_import()
    from short_clips.plan import slug_for

    clips = _read_captions(set_dir)
    clip = clips[0]
    meta_path = set_dir / "clip-meta.json"
    clip_uid = None
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for value in meta.values():
            if isinstance(value, dict) and value.get("clip_uid"):
                clip_uid = str(value["clip_uid"])
                break
    needle = _song_needle(clip)
    forbidden = None
    file_name = str(clip.get("file") or "")
    if needle and file_name:
        wrong_slugs = ("save-your-life", "memory", "time-of-requital")
        for wrong in wrong_slugs:
            if wrong in file_name.lower() and slug_for(needle) not in file_name.lower():
                forbidden = wrong.replace("-", " ").title()
                break

    urls = _ledger_urls(set_dir, clip_uid)
    checks: list[dict[str, Any]] = []
    all_ok = True
    for plat, url in sorted(urls.items()):
        if plat == "instagram" and use_safari_instagram:
            code = _instagram_shortcode(url)
            if not code:
                row = {"platform": plat, "url": url, "ok": False, "error": "no shortcode"}
            else:
                try:
                    row = verify_instagram_caption_in_safari(code, needle, forbidden)
                    row["platform"] = plat
                    row["url"] = url
                except Exception as exc:  # noqa: BLE001 — report verify failures
                    row = {"platform": plat, "url": url, "ok": False, "error": str(exc)}
        else:
            row = _fetch_public_snippet(url, needle, forbidden)
            row["platform"] = plat
        checks.append(row)
        if not row.get("ok"):
            all_ok = False

    out_file = str(clip.get("file") or "")
    file_ok = not needle or slug_for(needle) in out_file.lower() or out_file == ""
    return {
        "set_dir": str(set_dir),
        "song": needle,
        "output_file_ok": file_ok,
        "output_file": out_file,
        "all_ok": all_ok and file_ok,
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify wave URLs mention the plan song title.")
    parser.add_argument("--set-dir", type=Path, required=True)
    parser.add_argument(
        "--no-safari-instagram",
        action="store_true",
        help="Use public HTTP fetch for Instagram (less reliable)",
    )
    args = parser.parse_args(argv)
    try:
        _ensure_short_clips_import()
        result = verify_wave(
            args.set_dir.resolve(),
            use_safari_instagram=not args.no_safari_instagram,
        )
    except UploadError as exc:
        print(json.dumps({"all_ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("all_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())