"""TikTok Studio upload via Playwright + cookies imported from Safari (headless)."""

from __future__ import annotations

import os
import time
from pathlib import Path

from playwright.sync_api import Page

from upload_short.caption import Caption
from upload_short.errors import UploadError
from upload_short.result import UploadResult
from upload_short.safari_cookies import tiktok_uploader_cookies

STUDIO_UPLOAD_URL = "https://www.tiktok.com/tiktokstudio/upload?from=creator_center&lang=en"


def _strip_studio_modals(page: Page) -> None:
    page.keyboard.press("Escape")
    page.evaluate(
        """() => {
        document.querySelectorAll(
          '[class*="TUXModal"], [class*="common-modal"], [data-floating-ui-portal]'
        ).forEach((node) => node.remove());
    }"""
    )
    time.sleep(0.25)


def _patch_tiktok_uploader() -> None:
    import tiktok_uploader.upload as tu

    def set_description(page: Page, description: str) -> None:
        if not description:
            return
        _strip_studio_modals(page)
        text = description.encode("utf-8", "ignore").decode("utf-8")
        page.evaluate(
            """(body) => {
            const el = document.querySelector('[contenteditable=true]');
            if (!el) throw new Error('no TikTok caption field');
            el.focus();
            document.execCommand('selectAll', false, null);
            document.execCommand('insertText', false, body);
        }""",
            text,
        )

    def _post_ready(page: Page) -> bool:
        return bool(
            page.evaluate(
                """() => {
                const byE2e = document.querySelector('[data-e2e="post_video_button"]');
                const btn = byE2e || Array.from(document.querySelectorAll('button')).find(
                  (b) => /^(post|publish)$/i.test((b.innerText || '').trim())
                );
                if (!btn) return false;
                if (btn.getAttribute('data-disabled') === 'true') return false;
                return !btn.disabled;
            }"""
            )
        )

    def _posted_ok(page: Page) -> bool:
        url = page.url or ""
        if "tiktokstudio/content" in url:
            return True
        return bool(
            page.evaluate(
                """() => {
                const t = document.body && document.body.innerText;
                if (!t) return false;
                return /video (has been )?uploaded|video published|视频已发布/i.test(t);
            }"""
            )
        )

    def post_video(page: Page) -> None:
        _strip_studio_modals(page)
        for _ in range(240):
            if _posted_ok(page):
                return
            if _post_ready(page):
                page.evaluate(
                    """() => {
                    const byE2e = document.querySelector('[data-e2e="post_video_button"]');
                    const btn = byE2e || Array.from(document.querySelectorAll('button')).find(
                      (b) => /^(post|publish)$/i.test((b.innerText || '').trim())
                    );
                    if (btn) btn.click();
                }"""
                )
                time.sleep(1.5)
                page.evaluate(
                    """() => {
                    const now = Array.from(document.querySelectorAll('button')).find(
                      (b) => /post now/i.test((b.innerText || ''))
                    );
                    if (now) now.click();
                }"""
                )
                time.sleep(2)
                _strip_studio_modals(page)
            if _posted_ok(page):
                return
            time.sleep(2)
        raise UploadError("TikTok Studio post not confirmed; check Studio for a draft")

    def go_to_upload(page: Page) -> None:
        if "tiktokstudio/upload" not in (page.url or ""):
            page.goto(STUDIO_UPLOAD_URL, wait_until="domcontentloaded")
        time.sleep(2)
        _strip_studio_modals(page)

    orig_complete = tu.complete_upload_form

    def set_video(page: Page, path: str = "", num_retries: int = 3, **kwargs) -> None:
        """Studio upload: file input + wait for caption field (skip brittle xpath confirmation)."""
        _strip_studio_modals(page)
        last_error: Exception | None = None
        for _ in range(num_retries):
            try:
                file_input = page.locator("input[type='file']").first
                file_input.set_input_files(path)
                last_error = None
                break
            except Exception as exc:
                last_error = exc
                time.sleep(2)
        if last_error is not None:
            raise UploadError(f"TikTok file input failed: {last_error}") from last_error
        for _ in range(120):
            if page.locator("[contenteditable=true]").count() > 0:
                time.sleep(3)
                return
            time.sleep(2)
        raise UploadError("TikTok upload form did not become ready after selecting the file")

    def complete_upload_form(
        page: Page,
        path: str,
        description: str,
        schedule,
        skip_split_window: bool,
        *args,
        **kwargs,
    ) -> None:
        _strip_studio_modals(page)
        return orig_complete(page, path, description, schedule, True, *args, **kwargs)

    def noop_interactivity(page: Page, *args, **kwargs) -> None:
        _strip_studio_modals(page)

    tu._set_interactivity = noop_interactivity
    tu._go_to_upload = go_to_upload
    tu._set_video = set_video
    tu._set_description = set_description
    tu._post_video = post_video
    tu.complete_upload_form = complete_upload_form


def _studio_search_hint(caption: Caption) -> str:
    title = (caption.title or "").strip()
    if "—" in title:
        tail = title.split("—", 1)[-1].strip()
        if tail:
            return tail.split(".", 1)[0].strip() or tail[:40]
    body = (caption.description or "").strip()
    return body.split(",", 1)[0].strip()[:60] or "D.E.R.F."


def resolve_studio_video_id(search_hint: str, *, exclude: frozenset[str] | None = None) -> str:
    """Read the newest Studio post id matching ``search_hint`` (Playwright + Safari cookies)."""
    from playwright.sync_api import sync_playwright

    from upload_short.tiktok_studio_manage import list_video_ids_filtered

    blocked = exclude or frozenset()
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_cookies(tiktok_uploader_cookies())
        page = context.new_page()
        ids = list_video_ids_filtered(page, search_hint)
        browser.close()
    for vid in ids:
        if vid not in blocked:
            return vid
    raise UploadError(f"TikTok Studio list has no new post for search {search_hint!r}")


def publish_tiktok_from_safari(file_path: Path, caption: Caption) -> UploadResult:
    """Upload via TikTok Studio using Safari session cookies (Playwright webkit, headless)."""
    from tiktok_uploader.upload import upload_video

    video = Path(file_path).expanduser().resolve()
    if not video.is_file():
        raise UploadError(f"video not found: {video}")
    body = caption.studio_single_line_caption().strip()
    if not body:
        raise UploadError("empty TikTok caption")

    cookies_list = tiktok_uploader_cookies()
    _patch_tiktok_uploader()
    headless = (os.environ.get("TIKTOK_PLAYWRIGHT_HEADLESS") or "true").strip().lower() not in {
        "0",
        "false",
        "no",
    }
    failed = upload_video(
        str(video),
        body,
        cookies_list=cookies_list,
        browser="webkit",
        headless=headless,
    )
    if failed:
        raise UploadError("TikTok Safari/Studio upload failed (see logs); clip may be draft in Studio")
    hint = _studio_search_hint(caption)
    video_id = resolve_studio_video_id(hint)
    return UploadResult(
        id=video_id,
        url=f"https://www.tiktok.com/@derfmusic/video/{video_id}",
    )