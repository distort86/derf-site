"""Confirm a published clip page still carries the full-video link."""

from __future__ import annotations

from typing import Any, Callable
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

Fetcher = Callable[[str], str]
OEMBED_ENDPOINTS = (
    ("youtube.com", "https://www.youtube.com/oembed?format=json&url="),
    ("youtu.be", "https://www.youtube.com/oembed?format=json&url="),
    ("tiktok.com", "https://www.tiktok.com/oembed?url="),
)


class VerifyError(ValueError):
    """The public clip page could not be read or does not contain full_video."""


def verify_published(url: str, full_video: str, fetcher: Fetcher | None = None) -> dict[str, Any]:
    """Fetch the public clip URL and require ``full_video`` in the caption text.

    Args:
        url: Public Short, Clip, Reel, or TikTok URL.
        full_video: Full concert video URL that the caption must contain.
        fetcher: Optional function that returns the page or oEmbed body.

    Returns:
        The verified url, full_video, and status.

    Raises:
        VerifyError: The fetch failed or the caption omits full_video.
    """
    public_url = (url or "").strip()
    source = (full_video or "").strip()
    if not public_url:
        raise VerifyError("url is required")
    if not source:
        raise VerifyError("full_video is required")
    body = (fetcher or fetch_public_caption)(public_url)
    if source not in body:
        raise VerifyError("caption does not contain the full_video link")
    return {"url": public_url, "full_video": source, "status": "verified"}


def fetch_public_caption(url: str) -> str:
    """Return the public page and, when the platform offers it, the oEmbed document.

    Args:
        url: Public clip URL.

    Returns:
        Combined response text that should contain the posted caption.

    Raises:
        VerifyError: Every HTTP request failed.
    """
    targets = [url]
    oembed = _oembed_url(url)
    if oembed:
        targets.append(oembed)
    chunks: list[str] = []
    last_error: VerifyError | None = None
    for target in targets:
        try:
            chunks.append(_read_url(target))
        except VerifyError as exc:
            last_error = exc
    if not chunks:
        raise VerifyError(f"could not fetch {url}") from last_error
    return "\n".join(chunks)


def _read_url(url: str) -> str:
    request = Request(url, headers={"User-Agent": "derf-short-clips/1.0"})
    try:
        with urlopen(request, timeout=20) as response:
            return response.read().decode("utf-8", errors="replace")
    except URLError as exc:
        raise VerifyError(f"could not fetch {url}") from exc


def _oembed_url(url: str) -> str | None:
    lowered = url.lower()
    for host, endpoint in OEMBED_ENDPOINTS:
        if host in lowered:
            return endpoint + quote(url, safe="")
    return None
