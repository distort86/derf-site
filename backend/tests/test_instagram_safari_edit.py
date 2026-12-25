"""Unit checks for Instagram Safari edit helpers (no live Safari)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS = REPO_ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from upload_short import instagram_safari_edit as mod


def test_edit_parsing_rejects_missing_needle(monkeypatch):
    def fake_js(_code: str, _site: str) -> str:
        return json.dumps(
            {
                "ok": True,
                "status": 200,
                "caption_out": "Save Your Life — old text",
                "matches_sent": False,
            }
        )

    monkeypatch.setattr(mod, "run_safari_js", fake_js)
    monkeypatch.setattr(mod, "_navigate_instagram_tab", lambda _sc: None)
    try:
        mod.edit_reel_caption_in_safari(
            "1_2",
            "Vollständig — live\n#derf",
            expected_contains="Vollständig",
        )
        raise AssertionError("expected UploadError")
    except mod.UploadError as exc:
        assert "Vollständig" in str(exc)