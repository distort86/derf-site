"""CLI for the short-clip publish tools. Writes need --confirm."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from upload_short.host_env import load_upload_short_env

    load_upload_short_env()
except ImportError:
    pass

from tools.short_clips.clip_set import ClipSetError, list_pending
from tools.short_clips.mcp_server import serve_stdio
from tools.short_clips.publish import PLATFORMS, PublishError, publish_clip, publish_set
from tools.short_clips.upload import UploadError
from tools.short_clips.verify import VerifyError, verify_published


def main(argv: list[str] | None = None) -> int:
    """Run one publish command and print JSON.

    Args:
        argv: Optional argument list. Defaults to ``sys.argv[1:]``.

    Returns:
        0 on success, 2 on a refused request.
    """
    parser = argparse.ArgumentParser(description="Publish concert short clips without a browser.")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("mcp", help="Serve the MCP tools on stdio.")

    pending = sub.add_parser("list", help="List pending clips in a set directory.")
    pending.add_argument("--set-dir", required=True)

    publish = sub.add_parser("publish", help="Preview or publish one clip.")
    publish.add_argument("--set-dir", required=True)
    publish.add_argument("--platform", required=True, choices=PLATFORMS)
    publish.add_argument("--file", required=True)
    publish.add_argument("--caption")
    publish.add_argument("--confirm", action="store_true")

    publish_all = sub.add_parser("publish-set", help="Preview or publish a whole set.")
    publish_all.add_argument("--set-dir", required=True)
    publish_all.add_argument("--platform", action="append", dest="platforms", required=True)
    publish_all.add_argument("--confirm", action="store_true")

    verify = sub.add_parser("verify", help="Confirm a public URL still carries full_video.")
    verify.add_argument("--url", required=True)
    verify.add_argument("--full-video", required=True)

    args = parser.parse_args(argv)
    if args.command == "mcp":
        serve_stdio()
        return 0
    try:
        payload = _run(args)
    except (ClipSetError, PublishError, UploadError, VerifyError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(payload, ensure_ascii=False))
    return 0


def _run(args: argparse.Namespace) -> dict:
    if args.command == "list":
        return list_pending(Path(args.set_dir))
    if args.command == "publish":
        return publish_clip(
            args.set_dir,
            platform=args.platform,
            file_name=args.file,
            caption=args.caption,
            confirm=args.confirm,
        )
    if args.command == "publish-set":
        return publish_set(args.set_dir, platforms=args.platforms, confirm=args.confirm)
    return verify_published(args.url, args.full_video)


if __name__ == "__main__":
    raise SystemExit(main())
