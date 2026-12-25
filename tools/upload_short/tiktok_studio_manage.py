"""TikTok Studio post list helpers (Safari cookies + headless Playwright)."""

from __future__ import annotations

import os
import time
from playwright.sync_api import Page


STUDIO_POSTS_URL = "https://www.tiktok.com/tiktokstudio/content?tab=post&lang=en"


def _headless() -> bool:
    return (os.environ.get("TIKTOK_PLAYWRIGHT_HEADLESS") or "true").strip().lower() not in (
        "0",
        "false",
        "no",
    )


def open_posts_filtered(page: Page, search: str) -> None:
    page.goto(STUDIO_POSTS_URL, wait_until="networkidle", timeout=180_000)
    time.sleep(3)
    search_box = page.locator('input[placeholder*="Search"], input[type="search"]')
    search_box.first.fill(search)
    time.sleep(3)


def _row_icon_buttons(page: Page, video_id: str) -> list:
    return page.evaluate(
        """(vid) => {
        const link = [...document.querySelectorAll('a[href*="/video/"]')].find((a) => a.href.includes(vid));
        if (!link) return [];
        link.scrollIntoView({ block: 'center' });
        let node = link;
        for (let depth = 0; depth < 20; depth++) {
            node = node.parentElement;
            if (!node) break;
            const vids = [...node.querySelectorAll('a[href*="/video/"]')].filter((a) => a.href.includes(vid));
            const buttons = [...node.querySelectorAll('button')].filter((b) => !(b.innerText || '').trim());
            if (vids.length === 1 && buttons.length >= 3 && buttons.length <= 6) {
                return buttons
                    .sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left)
                    .map((b, index) => index);
            }
        }
        return [];
    }""",
        video_id,
    )


def click_row_menu(page: Page, video_id: str) -> bool:
    opened = page.evaluate(
        """(vid) => {
        const link = [...document.querySelectorAll('a[href*="/video/"]')].find((a) => a.href.includes(vid));
        if (!link) return false;
        link.scrollIntoView({ block: 'center' });
        const refRect = link.getBoundingClientRect();
        const rowY = refRect.top + refRect.height / 2;
        const buttons = [...document.querySelectorAll('button')].filter((b) => {
            if ((b.innerText || '').trim()) return false;
            const r = b.getBoundingClientRect();
            const centerY = r.top + r.height / 2;
            return Math.abs(centerY - rowY) < 40 && r.left > refRect.left - 80;
        }).sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left);
        if (!buttons.length) return false;
        buttons[buttons.length - 1].click();
        return true;
    }""",
        video_id,
    )
    return bool(opened)


def confirm_delete_dialog(page: Page) -> None:
    time.sleep(1.5)
    item = page.get_by_text("Delete", exact=True)
    if item.count():
        item.first.click(timeout=5000)
    time.sleep(1)
    confirm = page.locator("button").filter(has_text="Delete")
    if confirm.count():
        confirm.last.click(timeout=5000)
    time.sleep(5)


def list_video_ids_filtered(page: Page, search: str) -> list[str]:
    """Return ``item_id`` strings from Studio post search, newest first."""
    open_posts_filtered(page, search)
    ids = page.evaluate(
        """() => {
        return [...document.querySelectorAll('a[href*="/video/"]')]
          .map((a) => {
            const m = a.href.match(/\\/video\\/(\\d+)/);
            return m ? m[1] : "";
          })
          .filter(Boolean);
    }"""
    )
    seen: set[str] = set()
    ordered: list[str] = []
    for vid in ids:
        if vid not in seen:
            seen.add(vid)
            ordered.append(vid)
    return ordered


def delete_video_by_id(page: Page, video_id: str, *, search_hint: str) -> bool:
    open_posts_filtered(page, search_hint)
    if page.locator(f'a[href*="{video_id}"]').count() == 0:
        return True
    if not click_row_menu(page, video_id):
        return False
    confirm_delete_dialog(page)
    return page.locator(f'a[href*="{video_id}"]').count() == 0