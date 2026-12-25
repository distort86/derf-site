"""Public URL and platform id returned after one upload."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UploadResult:
    """One published clip.

    Attributes:
        url: Public URL of the published clip.
        id: Platform identifier of the published clip.
    """

    url: str
    id: str

    def as_json(self) -> dict[str, str]:
        """Return the CLI payload with ``url`` and ``id``."""
        return {"url": self.url, "id": self.id}
