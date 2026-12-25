"""TikTok uploads through the Content Posting API."""

from __future__ import annotations

import os
from pathlib import Path

import httpx

from upload_short.caption import Caption
from upload_short.credentials import store_tiktok_refresh_token
from upload_short.errors import UploadError
from upload_short.files import require_video_file
from upload_short.http import read_json, wait_until
from upload_short.result import UploadResult

TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
CREATOR_INFO_URL = "https://open.tiktokapis.com/v2/post/publish/creator_info/query/"
INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
INIT_DRAFT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
STATUS_URL = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"
ACCOUNT_NAME = "derfmusic"
PUBLIC_PRIVACY = "PUBLIC_TO_EVERYONE"


class TikTokClient:
    """Direct-post one vertical MP4 to the @derfmusic account."""

    def __init__(
        self,
        *,
        http: httpx.Client,
        client_key: str,
        client_secret: str,
        refresh_token: str,
        poll_interval: float = 2.0,
    ):
        self.http = http
        self.client_key = client_key
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.poll_interval = poll_interval

    def upload(
        self,
        file_path: str | Path,
        caption: Caption,
        cover: str | Path | None = None,
    ) -> UploadResult:
        """Direct-post ``file_path`` and return the public video URL.

        Args:
            file_path: Local MP4.
            caption: Title, description, and full-video link.
            cover: Unused. TikTok takes the cover from a video frame.

        Returns:
            The public video id and URL.

        Raises:
            UploadError: Token refresh, creator query, upload, or publish failed.
        """
        video = require_video_file(file_path)
        token, _scopes = self._refresh_access_token()
        mode = (os.environ.get("TIKTOK_POST_MODE") or "auto").strip().lower()
        if mode == "draft":
            return self._upload_draft(token, video)
        # D.E.R.F. tokens carry user.info.basic,video.upload,video.manage — not video.publish
        # (see derf-short-publish skill). Direct Post uses /v2/post/publish/video/init/ anyway.
        return self._upload_direct(token, video, caption)

    def _upload_direct(self, token: str, video: Path, caption: Caption) -> UploadResult:
        creator = self._creator_info(token)
        privacy = self._privacy_level(creator)
        size = video.stat().st_size
        initiated = self._tiktok_data(
            self.http.post(
                INIT_URL,
                headers=self._bearer(token),
                json={
                    "post_info": {
                        "title": caption.social_caption,
                        "privacy_level": privacy,
                        "disable_duet": False,
                        "disable_comment": False,
                        "disable_stitch": False,
                        "brand_content_toggle": False,
                        "brand_organic_toggle": False,
                    },
                    "source_info": {
                        "source": "FILE_UPLOAD",
                        "video_size": size,
                        "chunk_size": size,
                        "total_chunk_count": 1,
                    },
                },
            ),
            "TikTok publish init",
        )
        publish_id = str(initiated.get("publish_id") or "")
        upload_url = str(initiated.get("upload_url") or "")
        if not publish_id or not upload_url:
            raise UploadError("TikTok publish init returned no publish_id or upload_url")
        self._put_video_file(upload_url, video, size)
        video_id = self._wait_for_publish(token, publish_id)
        username = str(creator.get("creator_username") or ACCOUNT_NAME)
        return UploadResult(id=video_id, url=f"https://www.tiktok.com/@{username}/video/{video_id}")

    def _upload_draft(self, token: str, video: Path) -> UploadResult:
        """Send a draft to the creator inbox (scope ``video.upload`` only)."""
        size = video.stat().st_size
        initiated = self._tiktok_data(
            self.http.post(
                INIT_DRAFT_URL,
                headers=self._bearer(token),
                json={
                    "source_info": {
                        "source": "FILE_UPLOAD",
                        "video_size": size,
                        "chunk_size": size,
                        "total_chunk_count": 1,
                    },
                },
            ),
            "TikTok draft init",
        )
        publish_id = str(initiated.get("publish_id") or "")
        upload_url = str(initiated.get("upload_url") or "")
        if not publish_id or not upload_url:
            raise UploadError("TikTok draft init returned no publish_id or upload_url")
        self._put_video_file(upload_url, video, size)
        self._wait_for_inbox(token, publish_id)
        profile = f"https://www.tiktok.com/@{ACCOUNT_NAME}"
        return UploadResult(id=publish_id, url=profile)

    def _put_video_file(self, upload_url: str, video: Path, size: int) -> None:
        uploaded = self.http.put(
            upload_url,
            headers={
                "Content-Type": "video/mp4",
                "Content-Length": str(size),
                "Content-Range": f"bytes 0-{size - 1}/{size}",
            },
            content=video.read_bytes(),
        )
        if uploaded.status_code not in {200, 201}:
            raise UploadError(f"TikTok video upload failed with HTTP {uploaded.status_code}")

    def _refresh_access_token(self) -> tuple[str, str]:
        payload = read_json(
            self.http.post(
                TOKEN_URL,
                data={
                    "client_key": self.client_key,
                    "client_secret": self.client_secret,
                    "grant_type": "refresh_token",
                    "refresh_token": self.refresh_token,
                },
            ),
            "TikTok token refresh",
        )
        oauth_error = str(payload.get("error") or "").strip()
        if oauth_error:
            detail = str(payload.get("error_description") or oauth_error)
            raise UploadError(
                f"TikTok token refresh failed ({oauth_error}): {detail}. "
                "Re-authorise: brand/short-clips/.venv/bin/python tools/upload_short/tiktok_login.py"
            )
        block = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        token = str(block.get("access_token") or "")
        if not token:
            raise UploadError(
                "TikTok token refresh returned no access_token. "
                "Re-authorise: brand/short-clips/.venv/bin/python tools/upload_short/tiktok_login.py"
            )
        scopes = str(block.get("scope") or "")
        rotated = str(block.get("refresh_token") or "").strip()
        if rotated:
            self.refresh_token = rotated
            store_tiktok_refresh_token(rotated)
        return token, scopes

    def _creator_info(self, token: str) -> dict:
        return self._tiktok_data(
            self.http.post(CREATOR_INFO_URL, headers=self._bearer(token), json={}),
            "TikTok creator info",
        )

    def _privacy_level(self, creator: dict) -> str:
        options = creator.get("privacy_level_options") or []
        if PUBLIC_PRIVACY in options:
            return PUBLIC_PRIVACY
        raise UploadError("TikTok creator cannot publish a public video")

    def _wait_for_publish(self, token: str, publish_id: str) -> str:
        video_id = ""

        def published() -> bool:
            nonlocal video_id
            payload = self._tiktok_data(
                self.http.post(
                    STATUS_URL,
                    headers=self._bearer(token),
                    json={"publish_id": publish_id},
                ),
                "TikTok publish status",
            )
            status = str(payload.get("status") or "")
            if status == "FAILED":
                raise UploadError(f"TikTok publish failed: {payload.get('fail_reason') or status}")
            if status == "SEND_TO_USER_INBOX":
                raise UploadError(
                    "TikTok API sent the video to the creator inbox (sandbox / unaudited app). "
                    "Do not wait for a phone notification — re-upload with publish_tiktok_from_safari "
                    "or TIKTOK_USE_STUDIO=always."
                )
            if status != "PUBLISH_COMPLETE":
                return False
            ids = payload.get("publicaly_available_post_id") or []
            if not ids:
                raise UploadError("TikTok publish completed without a public video id")
            video_id = str(ids[0])
            if video_id.startswith("v_inbox"):
                raise UploadError(
                    "TikTok publish returned an inbox id, not a public item_id. "
                    "Use publish_tiktok_from_safari for the wave."
                )
            return True

        wait_until(
            published,
            interval=self.poll_interval,
            failure="TikTok publish did not finish",
        )
        return video_id

    def _wait_for_inbox(self, token: str, publish_id: str) -> None:
        def in_inbox() -> bool:
            payload = self._tiktok_data(
                self.http.post(
                    STATUS_URL,
                    headers=self._bearer(token),
                    json={"publish_id": publish_id},
                ),
                "TikTok draft status",
            )
            status = str(payload.get("status") or "")
            if status == "FAILED":
                raise UploadError(f"TikTok draft failed: {payload.get('fail_reason') or status}")
            return status in {"SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"}

        wait_until(
            in_inbox,
            interval=self.poll_interval,
            failure="TikTok draft did not reach the creator inbox",
        )

    def _tiktok_data(self, response: httpx.Response, action: str) -> dict:
        payload = read_json(response, action)
        error = payload.get("error") or {}
        code = str(error.get("code") or "ok")
        if code != "ok":
            raise UploadError(f"{action} failed: {error.get('message') or code}")
        data = payload.get("data")
        if not isinstance(data, dict):
            raise UploadError(f"{action} returned no data object")
        return data

    def _bearer(self, token: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
        }
