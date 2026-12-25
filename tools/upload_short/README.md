# upload-short

Thin API clients that upload one vertical MP4 to YouTube Shorts, VK Clips, Instagram Reels, or TikTok and print JSON `{ "url", "id" }`. Credentials come from named environment secrets. The command does not open Safari or any other browser.

Clipping stays in the operator clip workspace. This tool only uploads a finished file.

## Command

From the repository root:

```bash
python3 tools/upload-short \
  --platform youtube \
  --file /tmp/derf-short-clips/out/01-schmerz.mp4 \
  --caption /tmp/derf-short-clips/captions/01-schmerz.json \
  --cover /tmp/derf-short-clips/frames/01-schmerz.jpg
```

`--platform` is `youtube`, `vk`, `instagram`, or `tiktok`. `--caption` is a JSON file, or a JSON object, with the issue #96 fields `title`, `description`, and `full_video`. `--cover` is optional. `--dry-run` checks the file and caption and prints the same JSON shape without calling a platform.

A live run needs the secrets for that platform. Missing secrets fail closed.

## Caption

```json
{
  "title": "D.E.R.F. — Schmerz",
  "description": "Live fragment from the concert video.",
  "full_video": "https://vk.com/video-211531138_456239141"
}
```

If `description` does not already contain `full_video`, the client appends that link. Platforms with one text field receive the title, the description, and the full-video link together.

## YouTube Shorts

Channel `UCJHF9n2ttP_5xfiY1W9QyaA`. A vertical video of this length is classified as a Short after `videos.insert`. A custom cover uses `thumbnails.set` after processing succeeds.

**One upload per daily anchor.** Call `upload-short --platform youtube` once. Do **not** upload the same MP4 again through YouTube Studio as a normal long-form «Видео» — that duplicates the Short in the channel feed. Descriptions include `#Shorts` in the first line. See `.cursor/skills/derf-short-publish/WAVE-PLAYBOOK.md`.

1. Create a Google Cloud project and enable YouTube Data API v3.
2. Create an OAuth desktop or web client.
3. Authorise the channel owner once with offline access and scopes `https://www.googleapis.com/auth/youtube.upload` and `https://www.googleapis.com/auth/youtube.readonly`.
4. Store the refresh token. Do not commit it.

| Secret | Purpose |
| --- | --- |
| `YOUTUBE_CLIENT_ID` | OAuth client id |
| `YOUTUBE_CLIENT_SECRET` | OAuth client secret |
| `YOUTUBE_REFRESH_TOKEN` | Offline refresh token for the channel owner |

`--cover` is a local JPEG or PNG.

## VK Clips

Community `-211531138`. The client follows the clip publish flow: `shortVideo.create`, upload the file, wait for encode, `shortVideo.edit`, `shortVideo.publish`. Official `video.save` remains the documented method for ordinary community videos; this tool publishes clips so the result matches the cabinet clip URLs from issue #96.

1. Create a VK app.
2. Obtain a **user** access token for a community **admin** (`video`, `groups`, `offline`). Keys from **Сообщество → Работа с API** are *community group tokens* — they return VK error 27 on `shortVideo.*` and do not work here. Check with `python3 tools/upload_short/validate_upload_secrets.py` (`vk token kind: clips_ok`). The `video` right is issued by VK support at `devsupport@corp.vk.com` when a user token still cannot call clip methods.
3. Store the token. Do not commit it.

| Secret | Purpose |
| --- | --- |
| `VK_UPLOAD_TOKEN` | User access token with clip publish rights (not the group API key) |
| `VK_GROUP_ID` | Optional. Defaults to `211531138` |

VK chooses the clip cover from encoded frames. `--cover` is ignored.

## Instagram Reels

Business account `derf.band`. The client creates a Reels container with resumable upload, sends the local MP4 to `rupload.facebook.com`, waits until the container is `FINISHED`, then publishes.

1. Create a Meta app with Facebook Login for Business.
2. Connect the Facebook Page that owns `derf.band`.
3. Grant `instagram_basic`, `instagram_content_publish`, and `pages_read_engagement`.
4. Store a long-lived Page or user token and the Instagram user id. Do not commit them.

| Secret | Purpose |
| --- | --- |
| `INSTAGRAM_ACCESS_TOKEN` | Long-lived Graph API token |
| `INSTAGRAM_USER_ID` | Instagram professional account id |

`--cover` must be a public image URL. Instagram fetches `cover_url`; it does not accept a local file.

## TikTok

Account `@derfmusic`. The client refreshes the user token, queries creator info, initialises a Content Posting API direct post with `FILE_UPLOAD`, sends the file, and waits for `PUBLISH_COMPLETE`. Unaudited apps can post only to a private account.

1. Register an app on the TikTok for Developers portal.
2. Add Content Posting API and turn on Direct Post.
3. Enable **Content Posting API** with **Direct Post** in the TikTok developer app. On **@derfmusic** the granted OAuth scopes are **`user.info.basic`**, **`video.upload`**, and **`video.manage`** — there is **no `video.publish` on the token** (do not ask the owner to “enable video.publish”). CLI posts through Direct Post init with `video.upload`. Do **not** use API inbox drafts (`TIKTOK_POST_MODE=draft`): the mobile app may hang on the inbox notification. Unaudited apps may post **private** until TikTok audit passes.
4. Until app review is **approved**, OAuth uses **Sandbox**: create a sandbox, add **@derfmusic** as a target user, set the same redirect URI, and put the **sandbox** client key/secret in `upload-short.env` (production keys return `unauthorized_client` / `client_key`).
5. Authorise `@derfmusic` and store the refresh token. TikTok rotates the refresh token on each refresh. Set `TIKTOK_TOKEN_FILE` to a writable path outside git so the client can save the new token.

   On macOS, run OAuth in **Safari** (not an embedded agent browser):

   ```bash
   # ~/.config/derf/upload-short.env must list TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET
   brand/short-clips/.venv/bin/python tools/upload_short/tiktok_login.py
   ```

   Register redirect URI `https://derfband.com/tiktok-oauth/callback` under **Login Kit (Web)**. TikTok **does not accept** `localhost` for Web apps. After TikTok redirects to derfband.com, nginx forwards to `https://127.0.0.1:8765/callback` where the login script listens (self-signed TLS). Alternative: enable platform **Desktop** and register `https://127.0.0.1:8765/callback/` there instead. Override: `TIKTOK_REDIRECT_URI`. Developer portal: `open -a Safari 'https://developers.tiktok.com/portal/apps'`.

| Secret | Purpose |
| --- | --- |
| `TIKTOK_CLIENT_KEY` | App client key |
| `TIKTOK_CLIENT_SECRET` | App client secret |
| `TIKTOK_REFRESH_TOKEN` | User refresh token for `@derfmusic` |
| `TIKTOK_TOKEN_FILE` | Optional path that stores the latest rotated refresh token |

TikTok takes the cover from a video frame. `--cover` is ignored.

## Instagram caption edit (logged-in Safari)

When Graph tokens are empty but Safari has a `derf.band` session:

```bash
PYTHONPATH=tools python3 tools/upload_short/instagram_safari_edit.py \
  --media-id '4059146603120021755_73048559792' \
  --shortcode DhU_FRKM9D7 \
  --caption-file /tmp/derf-short-clips/…/captions.json \
  --expected-contains 'Song title from first line'
```

Fails unless the `edit_media` JSON response includes the expected substring.

## Wave caption verify

```bash
PYTHONPATH=tools python3 tools/upload_short/verify_wave_captions.py \
  --set-dir /tmp/derf-short-clips/YYYY-MM-DD/YYYY-MM-DD
```

Checks ledger / `publish-log.jsonl` URLs and (for Instagram) the logged-in Safari tab. Run before `sync-ledger`.

## VK clip audit (metrics + wall)

After publish, with a logged-in **Safari** tab on `vk.ru/derfmusic`:

```bash
PYTHONPATH=tools brand/short-clips/.venv/bin/python tools/upload_short/vk_clip_audit.py -211531138_456239209
```

Refreshes `VK_UPLOAD_TOKEN` in `upload-short.env`, prints views/likes, whether the clip appeared on the last N wall posts, and whether `video.get` listed it among recent group videos.

## Validate secrets (no values published)

```bash
brand/short-clips/.venv/bin/python tools/upload_short/validate_upload_secrets.py
```

Detects a **community/group** VK key (error 27 on `shortVideo.*`) and empty Instagram rows. After a successful `instagram-mcp-ai login`, the script copies `IG_ACCESS_TOKEN` into `INSTAGRAM_ACCESS_TOKEN` in `upload-short.env`.

## Tests

Recorded fixtures live in `fixtures/`. Backend pytest replays one fixture per platform and also runs the CLI `--dry-run` path. Live uploads are not part of CI.
