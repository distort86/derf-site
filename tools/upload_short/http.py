"""HTTP helpers shared by the platform upload clients."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx

from upload_short.errors import UploadError

DEFAULT_TIMEOUT = 600.0
POLL_ATTEMPTS = 150


def build_client() -> httpx.Client:
    """Return an HTTP client for live platform calls."""
    return httpx.Client(timeout=DEFAULT_TIMEOUT, follow_redirects=True)


def read_json(response: httpx.Response, action: str) -> dict[str, Any]:
    """Return a JSON object from ``response``.

    Args:
        response: HTTP response.
        action: Short label used in the error message.

    Returns:
        The decoded object.

    Raises:
        UploadError: The response is not a successful JSON object.
    """
    if response.status_code >= 400:
        raise UploadError(f"{action} failed with HTTP {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise UploadError(f"{action} returned a non-JSON body") from exc
    if not isinstance(payload, dict):
        raise UploadError(f"{action} returned a non-object JSON body")
    return payload


def wait_until(
    probe: Callable[[], bool],
    *,
    attempts: int = POLL_ATTEMPTS,
    interval: float,
    sleeper: Callable[[float], None] = time.sleep,
    failure: str,
) -> None:
    """Poll ``probe`` until it returns true.

    Args:
        probe: Callable that returns whether the platform is ready.
        attempts: Maximum number of probes.
        interval: Seconds to wait between probes.
        sleeper: Sleep function, replaced in tests.
        failure: Error message when the probes run out.

    Raises:
        UploadError: ``probe`` never returned true.
    """
    for attempt in range(attempts):
        if probe():
            return
        if attempt + 1 < attempts and interval:
            sleeper(interval)
    raise UploadError(failure)
