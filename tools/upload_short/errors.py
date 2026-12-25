"""Errors raised by the short-form upload clients."""

from __future__ import annotations


class UploadError(ValueError):
    """Raised when a clip, caption, secret, or platform response is unusable."""
