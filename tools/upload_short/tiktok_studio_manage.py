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
    icons = _row_icon_buttons(page, video_id)
    if not icons:
        return False
    page.evaluate(
        """(vid) => {
        const link = [...document.querySelectorAll('a[href*="/video/"]')].find((a) => a.href.includes(vid));
        let node = link;
        for (let depth = 0; depth < 20; depth++) {
            node = node.parentElement;
            if (!node) break;
            const vids = [...node.querySelectorAll('a[href*="/video/"]')].filter((a) => a.href.includes(vid));
            const buttons = [...node.querySelectorAll('button')].filter((b) => !(b.innerText || '').trim());
            if (vids.length === 1 && buttons.length >= 3 && buttons.length <= 6) {
                buttons.sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left);
                buttons[buttons.length - 1].click();
                return;
            }
        }
    }""",
        video_id,
    )
    return True


def confirm_delete_dialog(page: Page) -> None:
    time.sleep(1.5)
    page.evaluate(
        """() => {
        const pick = [...document.querySelectorAll('*')].find((el) => (el.innerText || '').trim() === 'Delete');
        if (pick) pick.click();
    }"""
    )
    time.sleep(1)
    page.evaluate(
        """() => {
        const buttons = [...document.querySelectorAll('button')];
        const confirm = buttons.reverse().find((b) => (b.innerText || '').trim() === 'Delete');
        if (confirm) confirm.click();
    }"""
    )
    time.sleep(5)


def delete_video_by_id(page: Page, video_id: str, *, search_hint: str) -> bool:
    open_posts_filtered(page, search_hint)
    if page.locator(f'a[href*="{video_id}"]').count() == 0:
        return True
    if not click_row_menu(page, video_id):
        return False
    confirm_delete_dialog(page)
    return page.locator(f'a[href*="{video_id}"]').count() == 0