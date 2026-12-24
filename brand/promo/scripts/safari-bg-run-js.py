#!/usr/bin/env python3
"""Execute JS in a background Safari tab (site: vk | instagram | tiktok)."""
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "safari-bg-tab.applescript"


def run_js(code: str, site: str = "vk") -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as handle:
        handle.write(code)
        path = handle.name
    try:
        proc = subprocess.run(
            ["osascript", str(SCRIPT), path, site],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr or proc.stdout)
        out = (proc.stdout or "").strip()
        if not out:
            detail = (proc.stderr or "").strip()
            raise RuntimeError(
                "Safari JavaScript returned empty stdout "
                f"(site={site!r}); shorten the script or split steps. {detail}".strip()
            )
        return out
    finally:
        Path(path).unlink(missing_ok=True)


if __name__ == "__main__":
    site = sys.argv[1] if len(sys.argv) > 1 else "vk"
    print(run_js(sys.stdin.read(), site))