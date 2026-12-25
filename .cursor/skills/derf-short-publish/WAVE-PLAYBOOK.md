# Daily short wave — playbook (verified Dec 2025–2026)

Operator + agent checklist. Canonical skill: `SKILL.md`.

## API-first ladder (migration)

Публиковать волну **сначала** скриптами/MCP; Safari и Studio — только fallback или post-publish оператором.

| Platform | Primary | MCP role | Fallback / operator |
| --- | --- | --- | --- |
| YouTube | `upload-short --platform youtube` | optional | Studio only to fix duplicates (delete extra «Видео») |
| TikTok | `upload-short` / `publish-today` (Content Posting API) | **After publish:** `account_user_post_list_get` (`tiktok-social`) | Studio: visibility, review, **cover**, sound (`TikTok` section below) |
| VK | `upload-short --platform vk` or `vk_bg_upload_clip.py` | wall/stories only (community token) | Safari session for user token if env clip upload fails |
| Instagram | `upload-short --platform instagram` or MCP `instagram_post_reel` (`apply`) | insights, comments, quota; post when token + doctor OK | Safari manual Reel; caption edit: `instagram_safari_edit.py` ≤2× then re-upload via API |

**Instagram token:** when `npx instagram-mcp-ai doctor` is green and insights work, treat Graph/MCP as primary for new Reels (square `*-ig-square.mp4`). Legacy note below about «tokens empty» applies only before OAuth is done.

**Ledger:** every primary path must still end in `ledger.jsonl` + `verify_wave_captions.py` before «wave closed».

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
- **Primary:** Graph `upload-short --platform instagram` or MCP `instagram_post_reel` with square file; `IG_WRITE_MODE=apply` or tool `apply:true` after owner approves caption text.
- If token/doctor fail → owner manual Reels + ledger from URL. Unified Login: `brand/promo/scripts/derf-ig-unified-login.mjs`; Explorer → long-lived: `brand/promo/scripts/derf-ig-pull-explorer-token.sh`; no ad-hoc `instagram-mcp-ai login` unless owner allows.
- **Caption fix (no Graph edit):** prefer **delete + re-upload** via API when caption is wrong at publish time. Else `instagram_safari_edit.py` (`--shortcode`, `--expected-contains`) ≤2 tries; HTTP 200 without caption match = fail (wave 2026-12-24).
- **Verify:** `tools/upload_short/verify_wave_captions.py --set-dir …` before `sync-ledger`. Owner manual IG caption fix counts as done when they say so.

## VK clips

- **Not** a wall post; **not** «Показать на главной сообщества» (Time of Requital lesson).
- `VK_UPLOAD_TOKEN` from «Работа с API» = **community_group_token** → error 27. Use:
  - `python3 tools/upload_short/vk_bg_upload_clip.py <mp4> <caption.json>` — user token from **background Safari** tab `vk.ru/derfmusic` via `vk-bg-tab.applescript` (no `activate`), `wallpost=0` in API.
- **`wallpost=0`:** clip is public at `vkvideo.ru/clip-…` and in `video.get`, but **not** attached to the community wall and often **missing** from `video.get?owner_id=-group&count=N` (short_video). Audit: `python3 tools/upload_short/vk_clip_audit.py -211531138_<id>`.
- Story alongside clip is OK.

## TikTok

- Prefer CLI `upload-short` / `publish-today`. Scopes: `user.info.basic`, `video.upload`, `video.manage` — no `video.publish`.
- **Sandbox / unaudited app:** Content Posting API may finish with **`SEND_TO_USER_INBOX`** (no phone notification). Do **not** treat that as a published wave row — CLI now errors and falls back to **`publish_tiktok_from_safari`**, which returns a real `item_id` from Studio search.
- **0 views / ~1% For You** on an existing Studio post: same fix as 24 Dec — **`publish_tiktok_from_safari`**, delete the stale duplicate in Studio, update `ledger.jsonl` + `publish-log.jsonl`.
- On `invalid_grant`: `tools/upload_short/tiktok_login.py` (Safari OAuth); **no** foreground TikTok Studio unless owner asks.
- Clear default filename in Studio description before typing caption (Memory left `01-memory` prefix; Time of Requital left `01-time-of-requital`).
- **`publish_tiktok_from_safari`:** uses `Caption.studio_single_line_caption()` — one line only (multi-line WebKit `insertText` → Studio «Something went wrong»). Wave text from `seo.py` `platforms.tiktok.description`; do not paste hashtag-only seed captions.
- **Caption hygiene:** seed Studio posts (21 Dec 2025) often have **hashtags only** — no song/VK link. Per-wave TikTok body = `D.E.R.F. — {song}, {context}` + VK link + tags (`seo.py`). Duplicate «D.E.R.F. — Song Song —» avoided when description already starts with the song name (`caption.py` `studio_single_line_caption`).
- CLI **does not** set a custom cover (`--cover` ignored); TikTok uses a video frame. A dark first frame can look like «no cover» on the profile grid. Re-upload experiment (Dec 2025): blank CDN thumb + 0 views → new `item_id` + proper caption + normal cover (You, Vollständig, Schmerz).

### After publish — TikTok Studio (operator)

When the day’s short went up via **TikTok Studio** (web) or API returned `PUBLISH_COMPLETE` but metrics look wrong, **before** closing the wave:

1. Open **https://www.tiktok.com/tiktokstudio** → **Posts** → today’s video.
2. **Visibility** — **Everyone** / public, not Only you or Friends.
3. **Status** — no **Under review** (or wait until it clears; Time of Requital wave: review then public).
4. **Edit → Cover** — pick a **bright** frame (not a black intro); **Save**. Repeat if the profile grid still shows an empty tile.
5. **Caption** — first line = song + live context; no stale `01-<wrong-song>` filename prefix.
6. **Sound** — no copyright warning / muted audio banner on the post card.

Do **not** steal focus with automation unless the owner asked; these steps are operator-first.

### After publish — MCP (`tiktok-social`) — agent

With **Settings → MCP → `tiktok-social`** logged in as **@derfmusic**, the agent can sanity-check distribution (not a full Studio replacement). See `docs/tiktok-social-mcp.md`.

| Check | MCP tool | Notes |
| --- | --- | --- |
| Account | `account_user_get` | `username` = `derfmusic` |
| Views / likes / caption | `account_user_post_list_get` | `filters.video_ids` = ledger `id`; fields include `video_views`, `reach`, `caption`, `thumbnail_url` |
| For You vs profile | same + field `impression_sources` | Healthy recent waves show most impressions from **For You**; **0% For You** + 0 views → investigate Studio status or wait 24–48h |
| Post missing from list | same | May indicate severe filter (e.g. copyright); post still public by URL is inconclusive |
| Under review / per-post visibility / sound warning | — | **Not** in organic MCP; use Studio |
| Custom cover chosen in UI | — | API may still return `thumbnail_url`; Studio cover step is manual |

Compare today’s `item_id` to the previous ledger TikTok row (e.g. Memory ~170 views, high For You %) — wave 2026-12-24: **Vollständig** at 0 views with 0% For You while **Memory** had ~99% For You.

Optional prompt for a logged-in agent chat: run `account_user_post_list_get` on all ids from `brand/short-clips/ledger.jsonl` where `platform` = `tiktok`.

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
| IG caption edit (fallback) | `PYTHONPATH=tools python3 tools/upload_short/instagram_safari_edit.py …` |
| IG post / insights (MCP) | `user-instagram` → `instagram_post_reel` (`apply`), `instagram_get_media_insights`, `instagram_get_account_insights` |
| TikTok distribution (MCP) | `tiktok-social` → `account_user_post_list_get` (see TikTok section) |

`./tools/short-clips` prepends `brand/short-clips/.venv/bin` to `PATH` (`yt-dlp`, `ffmpeg` helpers).

## Rejects

**Whole concert ban:** `selection-policy.yaml` → `blocked_events` (title/date tokens) and/or `blocked_source_urls` per VK id. Example: **Premiere Concert St. Petersburg 2024-02-01** — owner: nothing from that gig.

Failed previews → `rejected-clips.jsonl`; `propose-daily` tries another in-point on the **same** `source_url` only when the **recording** is still allowed.

## After the wave

- `tiktok_login.py` + CLI verify **after** all platforms for the day are in ledger, not mid-wave.
- Append every platform URL to `brand/short-clips/ledger.jsonl`.