"""MCP tool handlers for listing, publishing, and verifying short clips."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from tools.short_clips.clip_set import list_pending
from tools.short_clips.publish import publish_clip, publish_set
from tools.short_clips.upload import Uploader
from tools.short_clips.verify import verify_published

TOOL_DEFINITIONS = (
    {
        "name": "short_clips_list_pending",
        "description": "List rendered clips in a set directory (captions.json and out/*.mp4).",
        "inputSchema": {
            "type": "object",
            "properties": {"set_dir": {"type": "string"}},
            "required": ["set_dir"],
        },
    },
    {
        "name": "short_clips_publish",
        "description": (
            "Preview or publish one clip. Without confirm the tool returns the "
            "platform and caption and does not post."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "set_dir": {"type": "string"},
                "platform": {"type": "string"},
                "file": {"type": "string"},
                "caption": {"type": "string"},
                "confirm": {"type": "boolean"},
            },
            "required": ["set_dir", "platform", "file"],
        },
    },
    {
        "name": "short_clips_publish_set",
        "description": (
            "Preview or publish every pending clip to an explicit platform list. "
            "Without confirm the tool returns captions and does not post."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "set_dir": {"type": "string"},
                "platforms": {"type": "array", "items": {"type": "string"}},
                "confirm": {"type": "boolean"},
            },
            "required": ["set_dir", "platforms"],
        },
    },
    {
        "name": "short_clips_verify",
        "description": "Fetch a public clip URL and confirm the caption contains the full_video link.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "full_video": {"type": "string"},
            },
            "required": ["url", "full_video"],
        },
    },
)


def list_tools() -> list[dict[str, Any]]:
    """Return the MCP tool descriptors."""
    return [dict(tool) for tool in TOOL_DEFINITIONS]


def call_tool(
    name: str,
    arguments: dict[str, Any] | None = None,
    uploader: Uploader | None = None,
) -> dict[str, Any]:
    """Run one publish tool and return its JSON result.

    Args:
        name: Tool name from ``list_tools``.
        arguments: Tool arguments.
        uploader: Optional upload function used by tests.

    Returns:
        The tool result object.

    Raises:
        ValueError: The tool name is unknown.
    """
    args = arguments or {}
    if name == "short_clips_list_pending":
        return list_pending(Path(args["set_dir"]))
    if name == "short_clips_publish":
        return publish_clip(
            args["set_dir"],
            platform=str(args["platform"]),
            file_name=str(args["file"]),
            caption=args.get("caption"),
            confirm=args.get("confirm") is True,
            uploader=uploader,
        )
    if name == "short_clips_publish_set":
        return publish_set(
            args["set_dir"],
            platforms=list(args.get("platforms") or []),
            confirm=args.get("confirm") is True,
            uploader=uploader,
        )
    if name == "short_clips_verify":
        return verify_published(str(args["url"]), str(args["full_video"]))
    raise ValueError(f"unknown tool {name}")
