# Publish concert short clips

These tools post a rendered clip set to YouTube Shorts, VK Clips, Instagram Reels, and TikTok. They call the `upload-short` command from the platform upload module. They do not drive Safari or any other browser.

The clipping pipeline writes the set: `captions.json` plus `out/*.mp4`. Wave scheduling and `propose-week` live in `brand/short-clips/AUTOMATION.md` (`./tools/short-clips`). This document covers publishing only.

## Tools

An MCP client starts the server from the repository root:

```bash
python3 -m tools.short_clips mcp
```

| Tool | What it does |
| --- | --- |
| `short_clips_list_pending` | Reads `captions.json` and lists clips whose MP4 is in `out/`. |
| `short_clips_publish` | Previews or posts one `{ platform, file, caption }`. |
| `short_clips_publish_set` | Previews or posts every pending clip to an explicit platform list. |
| `short_clips_verify` | Fetches the public URL and, when the platform offers it, the oEmbed document, then checks that the caption contains the `full_video` link. |

The same commands are available without MCP:

```bash
python3 -m tools.short_clips list --set-dir /tmp/derf-short-clips
python3 -m tools.short_clips publish --set-dir /tmp/derf-short-clips --platform youtube --file 01-schmerz.mp4
python3 -m tools.short_clips publish-set --set-dir /tmp/derf-short-clips --platform youtube --platform vk --platform instagram --platform tiktok
python3 -m tools.short_clips verify --url https://youtube.com/shorts/VIDEO_ID --full-video https://vkvideo.ru/video-211531138_456239141
```

A write without `--confirm` (or with `"confirm": false`) returns the platform list and caption preview and does not post. Pass `--confirm` only after that preview is the clip you intend to publish.

Each successful post appends one JSON line to `publish-log.jsonl` in the set directory. Copy those URLs into the issue inbox note.

Captions stay in British English. The public name is D.E.R.F. Song titles stay as published.

## Secrets and OAuth refresh

The MCP server holds no tokens. `upload-short` reads these names from the environment:

* `YOUTUBE_CLIENT_ID`
* `YOUTUBE_CLIENT_SECRET`
* `YOUTUBE_REFRESH_TOKEN`
* `VK_UPLOAD_TOKEN`
* `INSTAGRAM_ACCESS_TOKEN`
* `INSTAGRAM_USER_ID`
* `TIKTOK_CLIENT_KEY`
* `TIKTOK_CLIENT_SECRET`
* `TIKTOK_REFRESH_TOKEN`

YouTube and TikTok refresh tokens are exchanged by the upload client when an access token expires. Do not put secret values in git, in the MCP config, or in chat.

From a machine with those secrets configured, an agent can publish a four-file test set to all four platforms without Safari.

## Rate limits

`short_clips_publish_set` posts sequentially: one clip, one platform, then the next. If a platform returns a rate-limit error, stop and retry that clip later. Do not start a second browser session to finish the set.

## Cursor

```json
{
  "mcpServers": {
    "derf-short-clips": {
      "command": "python3",
      "args": ["-m", "tools.short_clips", "mcp"]
    }
  }
}
```

Set the working directory to the repository root so `tools.short_clips` imports.
