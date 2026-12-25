"""Command-line entry for ``upload-short``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from upload_short.caption import load_caption
from upload_short.errors import UploadError
from upload_short.publish import PLATFORMS, upload_short


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments, upload one clip, and print JSON ``{url, id}``.

    Args:
        argv: Argument list without the program name. Defaults to ``sys.argv``.

    Returns:
        ``0`` on success, ``2`` on a refused input or a failed upload.
    """
    parser = argparse.ArgumentParser(prog="upload-short")
    parser.add_argument("--platform", required=True, choices=PLATFORMS)
    parser.add_argument("--file", required=True)
    parser.add_argument("--caption", required=True)
    parser.add_argument("--cover")
    parser.add_argument("--dry-run", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2
    try:
        caption = load_caption(args.caption)
        result = upload_short(
            args.platform,
            args.file,
            caption,
            args.cover,
            dry_run=args.dry_run,
        )
    except UploadError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    payload = result.as_json()
    if args.dry_run:
        payload["dry_run"] = True
        payload["platform"] = args.platform
    print(json.dumps(payload, ensure_ascii=False))
    return 0
