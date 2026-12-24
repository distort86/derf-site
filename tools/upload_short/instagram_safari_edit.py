"""Edit published Reel caption using Instagram Web API from a logged-in Safari tab."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from upload_short.errors import UploadError
from upload_short.safari_js import run_safari_js

IG_APP_ID = "936619743392459"


def _navigate_instagram_tab(shortcode: str | None) -> None:
    if shortcode:
        url = f"https://www.instagram.com/p/{shortcode.strip('/')}/"
        run_safari_js(f'location.href={json.dumps(url)}; "nav"', "instagram")
        return
    run_safari_js('typeof location.href !== "undefined" ? "stay" : "ok"', "instagram")


def edit_reel_caption_in_safari(
    media_id: str,
    caption: str,
    *,
    shortcode: str | None = None,
    expected_contains: str | None = None,
) -> dict[str, object]:
    """POST ``edit_media`` in the Instagram tab (httpOnly session cookies included).

    Args:
        media_id: Instagram compound id ``{pk}_{ds_user_id}``.
        caption: New caption text.
        shortcode: Optional permalink shortcode; opens ``/p/<shortcode>/`` before POST.
        expected_contains: When set, response caption must include this substring.

    Returns:
        Parsed API summary including ``caption_out`` head and match flags.

    Raises:
        UploadError: Safari tab or API response failed, or caption did not update.
    """
    text = caption.strip()
    if not text:
        raise UploadError("empty Instagram caption")
    _navigate_instagram_tab(shortcode)
    if shortcode:
        import time

        time.sleep(2.5)
    js = f"""
(function () {{
  var caption = {json.dumps(text)};
  var mediaId = {json.dumps(media_id)};
  var m = document.cookie.match(/csrftoken=([^;]+)/);
  if (!m) return JSON.stringify({{ok: false, error: "no csrftoken in Safari Instagram tab"}});
  var csrf = m[1];
  var params = new URLSearchParams();
  params.set("caption_text", caption);
  params.set("container_module", "edit_media_info");
  params.set("feed_position", "0");
  params.set("usertags", JSON.stringify({{in: []}}));
  params.set("is_carousel_bumped_post", "false");
  var xhr = new XMLHttpRequest();
  xhr.open("POST", "https://www.instagram.com/api/v1/media/" + mediaId + "/edit_media/", false);
  xhr.withCredentials = true;
  xhr.setRequestHeader("X-CSRFToken", csrf);
  xhr.setRequestHeader("X-IG-App-ID", "{IG_APP_ID}");
  xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
  xhr.setRequestHeader("X-ASBD-ID", "129477");
  xhr.send(params.toString());
  var body = xhr.responseText || "";
  if (xhr.status !== 200 || body.charAt(0) !== "{{") {{
    return JSON.stringify({{ok: false, status: xhr.status, body: body.slice(0, 400)}});
  }}
  var parsed = JSON.parse(body);
  var capOut = (parsed.media && parsed.media.caption && parsed.media.caption.text) || "";
  return JSON.stringify({{
    ok: true,
    status: xhr.status,
    caption_out: capOut,
    sent_len: caption.length,
    matches_sent: capOut === caption
  }});
}})()
"""
    raw = run_safari_js(js, "instagram")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise UploadError(f"Instagram Safari edit returned non-JSON: {raw[:200]}") from exc
    if not payload.get("ok"):
        raise UploadError(
            f"Instagram caption edit failed (status {payload.get('status')}): "
            f"{payload.get('error') or payload.get('body')}"
        )
    caption_out = str(payload.get("caption_out") or "")
    needle = (expected_contains or "").strip()
    if not needle and text:
        needle = text.splitlines()[0].strip()[:80]
    if needle and needle not in caption_out:
        raise UploadError(
            f"Instagram caption edit response missing {needle!r}: {caption_out[:120]!r}"
        )
    if not payload.get("matches_sent") and text and text not in caption_out:
        if len(caption_out) < max(20, len(text) // 4):
            raise UploadError(
                f"Instagram caption edit did not stick (got {len(caption_out)} chars): "
                f"{caption_out[:120]!r}"
            )
    return {
        "media_id": media_id,
        "shortcode": shortcode,
        "caption_len": len(caption_out),
        "matches_sent": bool(payload.get("matches_sent")),
        "caption_head": caption_out[:120],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Edit Instagram Reel caption via Safari session.")
    parser.add_argument("--media-id", required=True, help="Compound id pk_ds_user_id")
    parser.add_argument("--caption-file", type=Path, help="Plain text or captions.json row")
    parser.add_argument("--caption", help="Caption text (alternative to --caption-file)")
    parser.add_argument("--shortcode", help="Permalink shortcode for /p/<shortcode>/ tab")
    parser.add_argument(
        "--expected-contains",
        help="Fail unless response caption includes this substring (default: first line of caption)",
    )
    args = parser.parse_args(argv)
    text = (args.caption or "").strip()
    if args.caption_file:
        raw = args.caption_file.read_text(encoding="utf-8")
        if args.caption_file.suffix == ".json":
            data = json.loads(raw)
            if isinstance(data, dict) and "clips" in data:
                plat = (data["clips"][0].get("platforms") or {}).get("instagram") or {}
                text = str(plat.get("description") or plat.get("title") or "")
            else:
                text = str(data.get("description") or data.get("title") or raw)
        else:
            text = raw.strip()
    if not text:
        print("empty caption", file=sys.stderr)
        return 2
    expected = args.expected_contains or text.splitlines()[0][:40]
    result = edit_reel_caption_in_safari(
        args.media_id,
        text,
        shortcode=args.shortcode,
        expected_contains=expected,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())