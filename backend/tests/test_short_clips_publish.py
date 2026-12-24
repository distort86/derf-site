"""MCP publish tools for concert short clips (issue #233)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SHORT_CLIPS_PKG = REPO_ROOT / "brand" / "short-clips"
for entry in (str(REPO_ROOT), str(SHORT_CLIPS_PKG)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from short_clips.video_vf import instagram_square_file_name

from tools.short_clips.clip_set import ClipSetError, list_pending
from tools.short_clips.mcp_server import handle_rpc, list_tools
from tools.short_clips.publish import PublishError, publish_clip, publish_set
from tools.short_clips.tools import call_tool
from tools.short_clips.upload import UploadError, upload_short
from tools.short_clips.verify import VerifyError, verify_published

PLATFORMS = ("youtube", "vk", "instagram", "tiktok")
FULL_VIDEO = "https://vkvideo.ru/video-211531138_456239141"
CAPTION = (
    "D.E.R.F. — Schmerz, live at Ionoteka, 1 October 2025.\n"
    f"Full video: {FULL_VIDEO}\n"
    "https://derfband.com"
)
CLIP = {
    "file": "01-schmerz.mp4",
    "song": "Schmerz",
    "full_video": FULL_VIDEO,
    "title": "D.E.R.F. — Schmerz (live)",
    "description": CAPTION,
}
SECRET_NAMES = (
    "YOUTUBE_CLIENT_ID",
    "YOUTUBE_CLIENT_SECRET",
    "YOUTUBE_REFRESH_TOKEN",
    "VK_UPLOAD_TOKEN",
    "INSTAGRAM_ACCESS_TOKEN",
    "INSTAGRAM_USER_ID",
    "TIKTOK_CLIENT_KEY",
    "TIKTOK_CLIENT_SECRET",
    "TIKTOK_REFRESH_TOKEN",
)


def write_clip_set(root: Path, clips: list[dict] | None = None, missing: str | None = None) -> Path:
    """Write a captions.json and matching MP4 files under ``root``."""
    out = root / "out"
    out.mkdir(parents=True)
    rows = clips if clips is not None else [CLIP]
    (root / "captions.json").write_text(
        json.dumps({"set": "test-set", "clips": rows}, ensure_ascii=False),
        encoding="utf-8",
    )
    for row in rows:
        if row["file"] == missing:
            continue
        (out / row["file"]).write_bytes(b"fake-mp4")
        (out / instagram_square_file_name(row["file"])).write_bytes(b"fake-ig-square")
    return root


class FakeUploader:
    """Record upload calls and return a public URL per platform."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, Path, dict[str, str]]] = []

    def __call__(self, platform: str, file_path: Path, caption: dict[str, str]) -> dict[str, str]:
        self.calls.append((platform, file_path, caption))
        return {"url": f"https://example.test/{platform}/{file_path.name}", "id": f"{platform}-1"}


def test_list_pending_reads_captions_and_rendered_files(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    pending = list_pending(set_dir)
    assert pending["set"] == "test-set"
    assert pending["clips"] == [
        {
            "file": "01-schmerz.mp4",
            "path": str(set_dir / "out" / "01-schmerz.mp4"),
            "song": "Schmerz",
            "title": "D.E.R.F. — Schmerz (live)",
            "description": CAPTION,
            "full_video": FULL_VIDEO,
        }
    ]


def test_list_pending_refuses_a_missing_captions_file(tmp_path: Path) -> None:
    with pytest.raises(ClipSetError, match="captions.json"):
        list_pending(tmp_path)


def test_list_pending_omits_a_clip_whose_mp4_is_absent(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path, missing="01-schmerz.mp4")
    pending = list_pending(set_dir)
    assert pending["clips"] == []
    assert pending["missing"] == ["01-schmerz.mp4"]


def test_publish_without_confirm_returns_preview_and_does_not_upload(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    uploader = FakeUploader()
    result = publish_clip(
        set_dir,
        platform="youtube",
        file_name="01-schmerz.mp4",
        caption=CAPTION,
        confirm=False,
        uploader=uploader,
    )
    assert result["status"] == "preview"
    assert result["platform"] == "youtube"
    assert result["caption"] == CAPTION
    assert result["file"] == "01-schmerz.mp4"
    assert result["title"] == CLIP["title"]
    assert uploader.calls == []
    assert not (set_dir / "publish-log.jsonl").exists()


def test_publish_instagram_uploads_the_square_export(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    uploader = FakeUploader()
    square_name = instagram_square_file_name(CLIP["file"])
    result = publish_clip(
        set_dir,
        platform="instagram",
        file_name="01-schmerz.mp4",
        caption=CAPTION,
        confirm=True,
        uploader=uploader,
    )
    assert result["upload_file"] == square_name
    assert uploader.calls[0][1] == set_dir / "out" / square_name


def test_publish_instagram_refuses_without_square_export(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    square = set_dir / "out" / instagram_square_file_name(CLIP["file"])
    square.unlink()
    with pytest.raises(PublishError, match="1:1"):
        publish_clip(
            set_dir,
            platform="instagram",
            file_name="01-schmerz.mp4",
            caption=CAPTION,
            confirm=True,
        )


def test_publish_with_confirm_uploads_logs_and_returns_url(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    uploader = FakeUploader()
    result = publish_clip(
        set_dir,
        platform="youtube",
        file_name="01-schmerz.mp4",
        caption=CAPTION,
        confirm=True,
        uploader=uploader,
    )
    assert result == {
        "url": "https://example.test/youtube/01-schmerz.mp4",
        "status": "published",
        "platform": "youtube",
        "file": "01-schmerz.mp4",
        "upload_file": "01-schmerz.mp4",
        "id": "youtube-1",
    }
    assert uploader.calls == [
        (
            "youtube",
            set_dir / "out" / "01-schmerz.mp4",
            {"title": CLIP["title"], "description": CAPTION, "full_video": FULL_VIDEO},
        )
    ]
    log_line = json.loads((set_dir / "publish-log.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert log_line["url"] == result["url"]
    assert log_line["platform"] == "youtube"
    assert log_line["file"] == "01-schmerz.mp4"
    assert log_line["status"] == "published"


@pytest.mark.parametrize("platform", ["telegram", "safari", ""])
def test_publish_refuses_an_unknown_platform(tmp_path: Path, platform: str) -> None:
    set_dir = write_clip_set(tmp_path)
    with pytest.raises(PublishError, match="platform"):
        publish_clip(
            set_dir,
            platform=platform,
            file_name="01-schmerz.mp4",
            caption=CAPTION,
            confirm=True,
            uploader=FakeUploader(),
        )


def test_publish_refuses_a_caption_without_the_full_video_link(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    with pytest.raises(PublishError, match="full_video"):
        publish_clip(
            set_dir,
            platform="vk",
            file_name="01-schmerz.mp4",
            caption="D.E.R.F. — Schmerz, live at Ionoteka.",
            confirm=True,
            uploader=FakeUploader(),
        )


def test_publish_set_requires_an_explicit_platform_list(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    with pytest.raises(PublishError, match="platform"):
        publish_set(set_dir, platforms=[], confirm=True, uploader=FakeUploader())


def test_publish_set_preview_lists_every_platform_and_caption(tmp_path: Path) -> None:
    clips = [
        CLIP,
        {
            **CLIP,
            "file": "02-vampir.mp4",
            "song": "Вампир",
            "title": "D.E.R.F. — Вампир (live)",
            "full_video": "https://vkvideo.ru/video-211531138_456239128",
            "description": (
                "D.E.R.F. — Вампир, live at Ionoteka, 1 October 2025.\n"
                "Full video: https://vkvideo.ru/video-211531138_456239128\n"
                "https://derfband.com"
            ),
        },
    ]
    set_dir = write_clip_set(tmp_path, clips=clips)
    uploader = FakeUploader()
    result = publish_set(set_dir, platforms=list(PLATFORMS), confirm=False, uploader=uploader)
    assert result["status"] == "preview"
    assert result["platforms"] == list(PLATFORMS)
    assert [row["file"] for row in result["clips"]] == ["01-schmerz.mp4", "02-vampir.mp4"]
    assert result["clips"][0]["caption"] == CAPTION
    assert uploader.calls == []


def test_publish_set_confirm_posts_each_clip_to_each_platform(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    uploader = FakeUploader()
    result = publish_set(
        set_dir,
        platforms=["youtube", "tiktok"],
        confirm=True,
        uploader=uploader,
    )
    assert result["status"] == "published"
    assert [(row["platform"], row["file"]) for row in result["results"]] == [
        ("youtube", "01-schmerz.mp4"),
        ("tiktok", "01-schmerz.mp4"),
    ]
    assert [call[0] for call in uploader.calls] == ["youtube", "tiktok"]
    log_lines = (set_dir / "publish-log.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(log_lines) == 2


def test_upload_short_invokes_the_platform_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    video = tmp_path / "01-schmerz.mp4"
    video.write_bytes(b"fake-mp4")
    recorded: dict[str, object] = {}
    caption = {"title": CLIP["title"], "description": CAPTION, "full_video": FULL_VIDEO}

    def fake_run(command, check, capture_output, text):
        recorded["command"] = command
        recorded["caption"] = json.loads(command[command.index("--caption") + 1])

        class Result:
            returncode = 0
            stdout = json.dumps({"url": "https://youtube.com/shorts/abc", "id": "abc"})
            stderr = ""

        return Result()

    monkeypatch.setattr("tools.short_clips.upload.subprocess.run", fake_run)
    result = upload_short("youtube", video, caption, command=["upload-short"])
    assert result == {"url": "https://youtube.com/shorts/abc", "id": "abc"}
    command = recorded["command"]
    assert command[:6] == ["upload-short", "--platform", "youtube", "--file", str(video), "--caption"]
    assert recorded["caption"] == caption


def test_upload_short_refuses_when_the_platform_cli_is_missing(tmp_path: Path) -> None:
    video = tmp_path / "01-schmerz.mp4"
    video.write_bytes(b"fake-mp4")
    caption = {"title": CLIP["title"], "description": CAPTION, "full_video": FULL_VIDEO}
    with pytest.raises(UploadError, match="upload-short"):
        upload_short("youtube", video, caption, command=["upload-short-missing-for-test"])


def test_verify_accepts_a_caption_that_contains_the_full_video_link() -> None:
    def fetcher(url: str) -> str:
        assert url == "https://youtube.com/shorts/abc"
        return json.dumps({"title": "D.E.R.F. — Schmerz (live)", "description": CAPTION})

    result = verify_published(
        "https://youtube.com/shorts/abc",
        FULL_VIDEO,
        fetcher=fetcher,
    )
    assert result == {
        "url": "https://youtube.com/shorts/abc",
        "full_video": FULL_VIDEO,
        "status": "verified",
    }


def test_verify_refuses_a_caption_that_omits_the_full_video_link() -> None:
    def fetcher(url: str) -> str:
        return "D.E.R.F. live clip with no source link"

    with pytest.raises(VerifyError, match="full_video"):
        verify_published("https://youtube.com/shorts/abc", FULL_VIDEO, fetcher=fetcher)


def test_mcp_lists_the_four_publish_tools() -> None:
    names = [tool["name"] for tool in list_tools()]
    assert names == [
        "short_clips_list_pending",
        "short_clips_publish",
        "short_clips_publish_set",
        "short_clips_verify",
    ]


def test_mcp_publish_tool_preview_does_not_upload(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    uploader = FakeUploader()
    result = call_tool(
        "short_clips_publish",
        {
            "set_dir": str(set_dir),
            "platform": "instagram",
            "file": "01-schmerz.mp4",
            "caption": CAPTION,
            "confirm": False,
        },
        uploader=uploader,
    )
    assert result["status"] == "preview"
    assert result["caption"] == CAPTION
    assert uploader.calls == []
    refused = call_tool(
        "short_clips_publish",
        {
            "set_dir": str(set_dir),
            "platform": "instagram",
            "file": "01-schmerz.mp4",
            "caption": CAPTION,
            "confirm": "false",
        },
        uploader=uploader,
    )
    assert refused["status"] == "preview"
    assert uploader.calls == []


def test_mcp_initialize_and_tools_list_round_trip() -> None:
    init = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init["result"]["serverInfo"]["name"] == "derf-short-clips"
    listed = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    assert [tool["name"] for tool in listed["result"]["tools"]] == [
        "short_clips_list_pending",
        "short_clips_publish",
        "short_clips_publish_set",
        "short_clips_verify",
    ]


def test_clip_set_refuses_a_file_name_that_is_not_a_basename(tmp_path: Path) -> None:
    row = {**CLIP, "file": "../01-schmerz.mp4"}
    set_dir = write_clip_set(tmp_path, clips=[row])
    with pytest.raises(ClipSetError, match="basename"):
        list_pending(set_dir)


def test_publish_uses_the_captions_description_when_caption_is_omitted(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    result = publish_clip(
        set_dir,
        platform="youtube",
        file_name="01-schmerz.mp4",
        confirm=False,
        uploader=FakeUploader(),
    )
    assert result["caption"] == CAPTION


def test_cli_publish_without_confirm_prints_preview(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from tools.short_clips.__main__ import main

    set_dir = write_clip_set(tmp_path)
    exit_code = main(
        ["publish", "--set-dir", str(set_dir), "--platform", "youtube", "--file", "01-schmerz.mp4"]
    )
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "preview"
    assert payload["caption"] == CAPTION


def test_cli_publish_refuses_an_unknown_platform(tmp_path: Path) -> None:
    from tools.short_clips.__main__ import main

    set_dir = write_clip_set(tmp_path)
    with pytest.raises(SystemExit):
        main(["publish", "--set-dir", str(set_dir), "--platform", "telegram", "--file", "01-schmerz.mp4"])


def test_mcp_tools_call_returns_the_pending_list(tmp_path: Path) -> None:
    set_dir = write_clip_set(tmp_path)
    response = handle_rpc(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "short_clips_list_pending", "arguments": {"set_dir": str(set_dir)}},
        }
    )
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["clips"][0]["file"] == "01-schmerz.mp4"


def test_default_upload_refuses_when_the_repository_cli_is_absent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    video = tmp_path / "01-schmerz.mp4"
    video.write_bytes(b"fake-mp4")
    caption = {"title": CLIP["title"], "description": CAPTION, "full_video": FULL_VIDEO}
    monkeypatch.setattr("tools.short_clips.upload.DEFAULT_UPLOAD_CLI", tmp_path / "missing-upload-short")
    with pytest.raises(UploadError, match="upload-short"):
        upload_short("youtube", video, caption)


def test_docs_name_secret_setup_and_the_upload_cli() -> None:
    readme = (REPO_ROOT / "docs" / "short-clips-publish.md").read_text(encoding="utf-8")
    root = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "upload-short" in readme
    assert "confirm" in readme
    assert "without Safari" in readme
    for name in SECRET_NAMES:
        assert name in readme
    assert "docs/short-clips-publish.md" in root
