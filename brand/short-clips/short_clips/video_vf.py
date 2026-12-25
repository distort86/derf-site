"""ffmpeg vertical filters for mixed source resolutions."""

from __future__ import annotations

VERTICAL_SHORT = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
SQUARE_INSTAGRAM = "scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080"


def instagram_square_file_name(vertical_mp4: str) -> str:
    """Return the Instagram 1:1 sibling name for a vertical ``out/*.mp4`` basename."""
    name = vertical_mp4.strip()
    if name.lower().endswith(".mp4"):
        return f"{name[:-4]}-ig-square.mp4"
    return f"{name}-ig-square.mp4"


def vertical_crop_filter(preset_crop: str | None, width: int | None, height: int | None) -> str:
    """Return a safe 9:16 filter; named presets apply only when dimensions match."""
    if preset_crop and width == 1920 and height == 1080 and "656:0" in preset_crop:
        return f"crop={preset_crop},scale=1080:1920"
    if preset_crop and width == 1280 and height == 720 and "crop_x" in preset_crop:
        crop = preset_crop.replace("crop_x", "437")
        return f"crop={crop},scale=1080:1920"
    return VERTICAL_SHORT


def square_crop_filter(preset_crop: str | None, width: int | None, height: int | None) -> str:
    """Return a centered 1:1 filter for Instagram; horizontal 1080p stage crop aligns with vertical preset."""
    if preset_crop and width == 1920 and height == 1080 and "656:0" in preset_crop:
        return "crop=1080:1080:420:0,scale=1080:1080"
    return SQUARE_INSTAGRAM