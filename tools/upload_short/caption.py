"""Caption schema shared with the concert clip set from issue #96."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from upload_short.errors import UploadError

CAPTION_FIELDS = ("title", "description", "full_video")


@dataclass(frozen=True)
class Caption:
    """Title, description, and full-video link for one clip.

    Attributes:
        title: Short title shown on platforms that have a title field.
        description: Body text published with the clip.
        full_video: URL of the full concert recording.
    """

    title: str
    description: str
    full_video: str

    @property
    def description_with_link(self) -> str:
        """Return the description, appending ``full_video`` when it is missing."""
        if self.full_video in self.description:
            return self.description
        body = self.description.rstrip()
        if not body:
            return self.full_video
        return f"{body}\n{self.full_video}"

    @property
    def social_caption(self) -> str:
        """Return the caption used on platforms that publish one text field."""
        body = self.description_with_link
        if self.title and self.title not in body:
            return f"{self.title}\n\n{body}"
        return body

    def studio_single_line_caption(self) -> str:
        """Return one line for TikTok Studio WebKit (multi-line ``insertText`` breaks uploads)."""
        body = self.description_with_link.strip()
        title = (self.title or "").strip()
        if title and title not in body:
            song_tail = title.split("—", 1)[-1].strip() if "—" in title else ""
            if song_tail and body.lstrip().startswith(song_tail):
                text = body
            else:
                text = f"{title}\n\n{body}"
        else:
            text = body
        return " ".join(line.strip() for line in text.splitlines() if line.strip())


def load_caption(source: str | Path) -> Caption:
    """Load a caption from a JSON file or a JSON object string.

    Args:
        source: Path to a caption file, or a JSON object with the caption fields.

    Returns:
        The parsed caption.

    Raises:
        UploadError: The source is missing, is not JSON, or lacks a required field.
    """
    raw = _caption_text(source)
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise UploadError("caption must be a JSON object") from exc
    if not isinstance(payload, dict):
        raise UploadError("caption must be a JSON object")
    missing = [field for field in CAPTION_FIELDS if not str(payload.get(field) or "").strip()]
    if missing:
        raise UploadError(f"caption is missing {', '.join(missing)}")
    return Caption(
        title=str(payload["title"]).strip(),
        description=str(payload["description"]).strip(),
        full_video=str(payload["full_video"]).strip(),
    )


def _caption_text(source: str | Path) -> str:
    path = Path(source)
    if path.is_file():
        return path.read_text(encoding="utf-8")
    text = str(source).strip()
    if text.startswith("{"):
        return text
    raise UploadError(f"caption file is missing: {source}")
