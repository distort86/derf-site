"""VK Clips uploads for the D.E.R.F. community."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from upload_short.caption import Caption
from upload_short.errors import UploadError
from upload_short.files import require_video_file
from upload_short.http import read_json, wait_until
from upload_short.result import UploadResult

VK_API_URL = "https://api.vk.com/method"
VK_API_VERSION = "5.199"


class VkClipsClient:
    """Publish one vertical MP4 as a clip on the D.E.R.F. community."""

    def __init__(
        self,
        *,
        http: httpx.Client,
        access_token: str,
        group_id: int,
        poll_interval: float = 2.0,
    ):
        self.http = http
        self.access_token = access_token
        self.group_id = group_id
        self.poll_interval = poll_interval

    def upload(
        self,
        file_path: str | Path,
        caption: Caption,
        cover: str | Path | None = None,
    ) -> UploadResult:
        """Create, upload, and publish one community clip.

        Args:
            file_path: Local MP4.
            caption: Title, description, and full-video link.
            cover: Unused. VK clip covers come from the encoded frames.

        Returns:
            The clip id and the public clip URL.

        Raises:
            UploadError: Create, upload, encode, edit, or publish failed.
        """
        video = require_video_file(file_path)
        created = self._call(
            "shortVideo.create",
            {
                "group_id": self.group_id,
                "file_size": video.stat().st_size,
                "description": caption.social_caption,
                "wallpost": 0,
            },
        )
        upload_url = str(created.get("upload_url") or "")
        owner_id = created.get("owner_id")
        video_id = created.get("video_id")
        if not upload_url or owner_id is None or video_id is None:
            raise UploadError("VK shortVideo.create returned an incomplete upload session")
        uploaded = read_json(
            self.http.post(
                upload_url,
                files={"video_file": (video.name, video.read_bytes(), "video/mp4")},
            ),
            "VK clip upload",
        )
        video_hash = str(uploaded.get("video_hash") or uploaded.get("hash") or "")
        self._wait_until_encoded(owner_id, video_id, video_hash)
        self._call(
            "shortVideo.edit",
            {
                "owner_id": owner_id,
                "video_id": video_id,
                "description": caption.social_caption,
                "privacy_view": "all",
            },
        )
        self._call(
            "shortVideo.publish",
            {
                "owner_id": owner_id,
                "video_id": video_id,
                "license_agree": 1,
                "wallpost": 0,
            },
        )
        clip_id = f"{owner_id}_{video_id}"
        return UploadResult(id=clip_id, url=f"https://vkvideo.ru/clip{clip_id}")

    def _call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        payload = read_json(
            self.http.post(
                f"{VK_API_URL}/{method}",
                params={
                    **params,
                    "access_token": self.access_token,
                    "v": VK_API_VERSION,
                },
            ),
            f"VK {method}",
        )
        if payload.get("error"):
            error = payload["error"]
            message = error.get("error_msg") if isinstance(error, dict) else error
            code = error.get("error_code") if isinstance(error, dict) else None
            if code == 27:
                raise UploadError(
                    f"VK {method} failed: {message}. "
                    "VK_UPLOAD_TOKEN must be a USER access token (admin of the community, "
                    "with video scope), not a community/group key from «Работа с API»."
                )
            raise UploadError(f"VK {method} failed: {message}")
        response = payload.get("response")
        if not isinstance(response, dict):
            raise UploadError(f"VK {method} returned no response object")
        return response

    def _wait_until_encoded(self, owner_id: Any, video_id: Any, video_hash: str) -> None:
        def encoded() -> bool:
            params: dict[str, Any] = {"owner_id": owner_id, "video_id": video_id}
            if video_hash:
                params["hash"] = video_hash
            progress = self._call("shortVideo.encodeProgress", params)
            return bool(progress.get("is_ready"))

        wait_until(
            encoded,
            interval=self.poll_interval,
            failure="VK clip encoding did not finish",
        )
