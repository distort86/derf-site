"""Instagram Reels uploads through the Instagram Graph API."""

from __future__ import annotations

from pathlib import Path

import httpx

from upload_short.caption import Caption
from upload_short.errors import UploadError
from upload_short.files import is_public_url, require_video_file
from upload_short.http import read_json, wait_until
from upload_short.result import UploadResult

GRAPH_HOST = "https://graph.facebook.com"
GRAPH_VERSION = "v21.0"


class InstagramReelsClient:
    """Publish one vertical MP4 as a Reel on the derf.band account."""

    def __init__(
        self,
        *,
        http: httpx.Client,
        access_token: str,
        user_id: str,
        poll_interval: float = 2.0,
    ):
        self.http = http
        self.access_token = access_token
        self.user_id = user_id
        self.poll_interval = poll_interval

    def upload(
        self,
        file_path: str | Path,
        caption: Caption,
        cover: str | Path | None = None,
    ) -> UploadResult:
        """Upload ``file_path`` as a Reel and return the public URL.

        Args:
            file_path: Local MP4.
            caption: Title, description, and full-video link.
            cover: Optional public cover image URL.

        Returns:
            The media id and the Reel permalink.

        Raises:
            UploadError: Container creation, upload, processing, or publish failed.
        """
        video = require_video_file(file_path)
        body: dict[str, str | bool] = {
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption.social_caption,
            "share_to_feed": True,
        }
        if cover is not None:
            cover_url = str(cover)
            if not is_public_url(cover_url):
                raise UploadError("Instagram cover must be a public image URL")
            body["cover_url"] = cover_url
        created = read_json(
            self.http.post(
                f"{GRAPH_HOST}/{GRAPH_VERSION}/{self.user_id}/media",
                headers={"Authorization": f"Bearer {self.access_token}"},
                json=body,
            ),
            "Instagram Reel container",
        )
        container_id = str(created.get("id") or "")
        upload_uri = str(created.get("uri") or "")
        if not container_id or not upload_uri:
            raise UploadError("Instagram Reel container returned no id or uri")
        uploaded = read_json(
            self.http.post(
                upload_uri,
                headers={
                    "Authorization": f"OAuth {self.access_token}",
                    "offset": "0",
                    "file_size": str(video.stat().st_size),
                },
                content=video.read_bytes(),
            ),
            "Instagram Reel upload",
        )
        if uploaded.get("success") is False:
            raise UploadError("Instagram Reel upload failed")
        self._wait_until_finished(container_id)
        published = read_json(
            self.http.post(
                f"{GRAPH_HOST}/{GRAPH_VERSION}/{self.user_id}/media_publish",
                headers={"Authorization": f"Bearer {self.access_token}"},
                json={"creation_id": container_id},
            ),
            "Instagram Reel publish",
        )
        media_id = str(published.get("id") or "")
        if not media_id:
            raise UploadError("Instagram Reel publish returned no id")
        permalink = self._permalink(media_id)
        return UploadResult(id=media_id, url=permalink)

    def _wait_until_finished(self, container_id: str) -> None:
        def finished() -> bool:
            payload = read_json(
                self.http.get(
                    f"{GRAPH_HOST}/{GRAPH_VERSION}/{container_id}",
                    params={"fields": "status_code"},
                    headers={"Authorization": f"Bearer {self.access_token}"},
                ),
                "Instagram container status",
            )
            status = str(payload.get("status_code") or "")
            if status in {"ERROR", "EXPIRED"}:
                raise UploadError(f"Instagram container status is {status}")
            return status == "FINISHED"

        wait_until(
            finished,
            interval=self.poll_interval,
            failure="Instagram Reel container did not finish",
        )

    def _permalink(self, media_id: str) -> str:
        payload = read_json(
            self.http.get(
                f"{GRAPH_HOST}/{GRAPH_VERSION}/{media_id}",
                params={"fields": "permalink"},
                headers={"Authorization": f"Bearer {self.access_token}"},
            ),
            "Instagram Reel permalink",
        )
        permalink = str(payload.get("permalink") or "")
        if not permalink:
            raise UploadError("Instagram Reel permalink is missing")
        return permalink
