"""Run JavaScript in a background Safari tab (no window activate)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_RUNNER = _REPO / "brand" / "promo" / "scripts" / "safari-bg-run-js.py"


def run_safari_js(code: str, site: str) -> str:
    """Execute ``code`` in a Safari tab for ``site`` (``vk``, ``instagram``, ``tiktok``)."""
    proc = subprocess.run(
        [sys.executable, str(_RUNNER), site],
        input=code,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or proc.stdout or "safari-bg-run-js failed")
    return (proc.stdout or "").strip()