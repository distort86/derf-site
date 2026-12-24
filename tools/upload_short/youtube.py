"""YouTube Shorts uploads through the YouTube Data API."""

from __future__ import annotations

from pathlib import Path

import httpx

from upload_short.caption import Caption
from upload_short.errors import UploadError
from upload_short.files import require_cover_file, require_video_file
from upload_short.http import read_json, wait_until
from upload_short.result import UploadResult

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
THUMBNAIL_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"


class YoutubeShortsClient:
    """Upload one vertical MP4 as a single Short (one ``videos.insert`` per wave).

    Do not follow this with a second Studio upload of the same file as a regular video.
    """

    def __init__(
        self,
        *,
        http: httpx.Client,
        client_id: str,
        client_secret: str,
        refresh_token: str,
        poll_interval: float = 2.0,
    ):
        self.http = http
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.poll_interval = poll_interval

    def upload(
        self,
        file_path: str | Path,
        caption: Caption,
        cover: str | Path | None = None,
    ) -> UploadResult:
        """Upload ``file_path`` and return the Shorts URL.

        Args:
            file_path: Local MP4.
            caption: Title, description, and full-video link.
            cover: Optional local JPEG or PNG thumbnail.

        Returns:
            The video id and the Shorts URL.

        Raises:
            UploadError: Token refresh, upload, processing, or thumbnail upload failed.
        """
        video = require_video_file(file_path)
        token = self._refresh_access_token()
        video_id = self._insert_video(token, video, caption)
        if cover is not None:
            self._wait_until_processed(token, video_id)
            self._set_thumbnail(token, video_id, require_cover_file(cover))
        return UploadResult(id=video_id, url=f"https://youtube.com/shorts/{video_id}")

    def _refresh_access_token(self) -> str:
        payload = read_json(
            self.http.post(
                TOKEN_URL,
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": self.refresh_token,
                    "grant_type": "refresh_token",
                },
            ),
            "YouTube token refresh",
        )
        token = str(payload.get("access_token") or "")
        if not token:
            raise UploadError("YouTube token refresh returned no access_token")
        return token

    def _insert_video(self, token: str, video: Path, caption: Caption) -> str:
        size = video.stat().st_size
        start = self.http.post(
            UPLOAD_URL,
            params={"uploadType": "resumable", "part": "snippet,status"},
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(size),
                "X-Upload-Content-Type": "video/mp4",
            },
            json={
                "snippet": {
                    "title": caption.title,
                    "description": caption.description_with_link,
                },
                "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
            },
        )
        if start.status_code >= 400:
            raise UploadError(f"YouTube upload session failed with HTTP {start.status_code}")
        session_uri = start.headers.get("Location") or start.headers.get("location")
        if not session_uri:
            raise UploadError("YouTube upload session returned no Location")
        finished = read_json(
            self.http.put(
                session_uri,
                headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"},
                content=video.read_bytes(),
            ),
            "YouTube video upload",
        )
        video_id = str(finished.get("id") or "")
        if not video_id:
            raise UploadError("YouTube video upload returned no id")
        return video_id

    def _wait_until_processed(self, token: str, video_id: str) -> None:
        def processed() -> bool:
            payload = read_json(
                self.http.get(
                    VIDEOS_URL,
                    params={"part": "processingDetails", "id": video_id},
                    headers={"Authorization": f"Bearer {token}"},
                ),
                "YouTube processing status",
            )
            items = payload.get("items") or []
            if not items:
                return False
            status = (items[0].get("processingDetails") or {}).get("processingStatus")
            if status == "failed":
                raise UploadError("YouTube video processing failed")
            return status == "succeeded"

        wait_until(
            processed,
            interval=self.poll_interval,
            failure="YouTube video processing did not finish",
        )

    def _set_thumbnail(self, token: str, video_id: str, cover: Path) -> None:
        mime = "image/png" if cover.suffix.lower() == ".png" else "image/jpeg"
        response = self.http.post(
            THUMBNAIL_URL,
            params={"videoId": video_id},
            headers={"Authorization": f"Bearer {token}", "Content-Type": mime},
            content=cover.read_bytes(),
        )
        if response.status_code >= 400:
            raise UploadError(f"YouTube thumbnail upload failed with HTTP {response.status_code}")
