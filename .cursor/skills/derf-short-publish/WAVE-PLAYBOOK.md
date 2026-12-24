# Daily short wave — playbook (verified Dec 2025–2026)

Operator + agent checklist. Canonical skill: `SKILL.md`.

## Wave shape

- **One anchor short per calendar day** → TikTok, YouTube, VK, Instagram same day (`publish-schedule.yaml` offsets `0`).
- **Next day = new song/clip**, not a catch-up repost of yesterday’s anchor.
- **Preview → owner approval → render-set → publish preview → `--confirm`** only after explicit publish OK.

## YouTube — Shorts only, one upload

- Per anchor: **exactly one** `upload-short --platform youtube` / `publish --platform youtube`.
- **Do not** upload the same MP4 again via YouTube Studio as a normal **«Видео»** (horizontal/long upload flow). That duplicate happened on Memory (Dec 2025); owner: Shorts wave must not create a second regular video.
- API: single `videos.insert`; vertical ≤60s becomes a Short. Description starts with **`#Shorts`** (see `seo.py`).
- Ledger guard: `upload_short.wave_guards.require_single_youtube_upload` refuses a second API post for the same `clip_uid`.
- If a duplicate already exists on the channel, delete/hide the extra **regular** upload in Studio; keep the Short URL in `ledger.jsonl`.

## Instagram

- **`render-set`:** `out/NN-song[-date].mp4` (9:16) + `out/NN-song-ig-square.mp4` (1080×1080). Filename slug must match **today’s song** (see `output_file_corrections` in render JSON).
- Publish / manual upload uses **square** file only. Before upload, confirm Studio/Web did not prefill description from an old filename.
- Meta API tokens often empty; developer pending → owner manual Reels + agent adds ledger row from URL. No `instagram-mcp-ai login` on `127.0.0.1:8723` unless owner allows (breaks network).
- **Caption fix:** `tools/upload_short/instagram_safari_edit.py` with `--shortcode` + `--expected-contains`; parses response caption, not HTTP 200 alone. ≤2 automated tries, then owner manual (wave 2026-12-24 lesson).
- **Verify:** `tools/upload_short/verify_wave_captions.py --set-dir …` before `sync-ledger`. Owner manual IG caption fix counts as done when they say so.

## VK clips

- **Not** a wall post; **not** «Показать на главной сообщества» (Time of Requital lesson).
- `VK_UPLOAD_TOKEN` from «Работа с API» = **community_group_token** → error 27. Use:
  - `python3 tools/upload_short/vk_bg_upload_clip.py <mp4> <caption.json>` — user token from **background Safari** tab `vk.ru/derfmusic` via `vk-bg-tab.applescript` (no `activate`), `wallpost=0` in API.
- Story alongside clip is OK.

## TikTok

- Prefer CLI `upload-short` / `publish-today`. Scopes: `user.info.basic`, `video.upload`, `video.manage` — no `video.publish`.
- On `invalid_grant`: repair token only if owner allows localhost OAuth; **no** foreground TikTok Studio unless owner asks.
- Clear default filename in Studio description before typing caption (Memory left `01-memory` prefix).

## Browser / focus

- **All automation in the background.** No Computer Use screen takeover, no `open -a Safari` / `activate` during owner work.
- Allowed: Cursor Browser background tab; VK `vk-bg-*` JavaScript in an existing Safari tab.

## Tooling

| Step | Command |
| --- | --- |
| Catalog | `./tools/short-clips sync-catalog --force` |
| Propose | `./tools/short-clips propose-daily --date YYYY-MM-DD` |
| Preview | `./tools/short-clips preview-daily --output-dir /tmp/derf-daily-preview` |
| Approve plan | set `approved: true` in plan / `approve_daily_short` |
| Render | `./tools/short-clips render-set --plan … --output-dir … --media-root …` |
| Publish wave | `./tools/short-clips publish-today --date …` then `--confirm` |
| VK bg API | `tools/upload_short/vk_bg_upload_clip.py` |
| Secrets check | `PYTHONPATH=tools python3 tools/upload_short/validate_upload_secrets.py` |
| Ledger | `./tools/short-clips sync-ledger --set-dir …` |
| Caption verify | `PYTHONPATH=tools python3 tools/upload_short/verify_wave_captions.py --set-dir …` |
| IG caption edit | `PYTHONPATH=tools python3 tools/upload_short/instagram_safari_edit.py …` |

`./tools/short-clips` prepends `brand/short-clips/.venv/bin` to `PATH` (`yt-dlp`, `ffmpeg` helpers).

## Rejects

**Whole concert ban:** `selection-policy.yaml` → `blocked_events` (title/date tokens) and/or `blocked_source_urls` per VK id. Example: **Premiere Concert St. Petersburg 2024-02-01** — owner: nothing from that gig.

Failed previews → `rejected-clips.jsonl`; `propose-daily` tries another in-point on the **same** `source_url` only when the **recording** is still allowed.

## After the wave

- `tiktok_login.py` + CLI verify **after** all platforms for the day are in ledger, not mid-wave.
- Append every platform URL to `brand/short-clips/ledger.jsonl`.