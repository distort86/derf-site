---
name: derf-short-publish
description: >-
  Daily D.E.R.F. shorts: auto-sync official video catalog from derfband.com,
  rank by recency/production, propose vertical preview, owner approval, publish wave.
  Grok Build agent D.E.R.F. Shorts or ./tools/short-clips CLI.
---

# D.E.R.F. short publish

**Agent:** `agents/derf-shorts-publisher` (**D.E.R.F. Shorts**). **CLI:** `./tools/short-clips` from repo root.

## Catalog (automatic — do not hand-edit long candidate lists)

1. **`sync-catalog`** pulls every public **VK + YouTube** row from `https://derfband.com/api/v1/media/list?lang=en&media_type=video` (85+ items).
2. Drops **rehearsals / announcements** (`репетиция`, `announcement`, …).
3. Ranks each upload with **`selection-policy.yaml`**: official owner, mixed/Ionoteka credits, **newer concert dates**, song-scoped over full-show, blocked events removed. **`blocked_events`** include **Premiere Concert St. Petersburg 2024-02-01** (owner: no shorts from that gig). **`deprioritized_events`** (Свежесть Фест 2026-12-19) = second queue, not first pick.
4. Builds **`rotation`** = song titles sorted by best source score (fresh + professional first).
5. Caches 24h in `brand/short-clips/.cache/catalog.json`, snapshot in `sources.generated.yaml`.

`propose-daily`, `preview-daily`, and `propose-week` call this automatically. The agent tool `propose_daily_short` runs `sync-catalog` first.

### TikTok de-dupe

Skip any **song already on TikTok** from `ledger.jsonl` (same gallery master family), even if `clip_uid` is new. Propose the **next ranked song** not yet on TikTok.

### Song title cooldown

`repeat_song_days` = **`eligible_song_count`** from `./tools/short-clips sync-catalog` (now **13**). Same **normalized song title** cannot be the daily anchor again until that many calendar days after the last ledger date — **including another concert master** (yesterday Memory + today Memory on a different VK file is not OK). Align yaml when `eligible_song_count` drifts. Same `clip_uid` and TikTok VK master+song pairs are separate guards.

Failed owner previews go to **`rejected-clips.jsonl`** as one **window** (`clip_uid`) — default: `propose-daily` tries another in-point on the **same** `source_url`. Whole **take** only when the owner явно отверг всю запись: `reject_scope: song_on_source` + `source_url` + `song`.

## Daily owner dialog

```bash
./tools/short-clips sync-catalog --force
./tools/short-clips preview-daily --output-dir /tmp/derf-daily-preview
```

Show the owner **`vertical_mp4` (9:16)** — that is the publishable short. Horizontal listen files are optional.

Then: SEO per platform → explicit approval → `render-set` → `publish_short_wave` preview → `--confirm`.

**Instagram — квадрат 1:1:** для Reels/ленты не заливать только 9:16. `render-set` пишет пару файлов в `out/`: вертикаль `01-song.mp4` и **квадрат** `01-song-ig-square.mp4` (1080×1080, центральный кроп). CLI `publish … --platform instagram` и ручной залив в Safari берут **квадрат**; в `captions.json` по-прежнему один `file` (вертикаль — якорь сета).

### Имена `out/*.mp4` и подпись в UI

- Базовое имя: `01-<slug песни>[-<date концерта>].mp4` из `propose-daily` / `render-set`. **Не** оставлять в плане `output_file` от другой песни (UI TikTok/Instagram подставляет имя файла в описание).
- `render-set` **переименует** `output_file`, если slug в имени не совпадает с полем `song`, и вернёт `output_file_corrections` в JSON.

### После публикации — verify caption

Перед `sync-ledger` и сообщением «волна закрыта»:

```bash
PYTHONPATH=tools python3 tools/upload_short/verify_wave_captions.py --set-dir /tmp/derf-short-clips/YYYY-MM-DD/…
```

Exit code `1` → не закрывать волну; для Instagram максимум **две** попытки фонового `edit_media`, дальше только владелец вручную.

**Instagram caption (API, фон Safari):**

```bash
PYTHONPATH=tools python3 tools/upload_short/instagram_safari_edit.py \
  --media-id '<pk>_<ds_user_id>' --shortcode '<shortcode>' \
  --caption-file /path/to/captions.json --expected-contains '<song title>'
```

Успех только если в ответе API в `media.caption.text` есть `--expected-contains` (или первая строка caption). HTTP 200 без совпадения = ошибка. **Не** использовать Computer Use для правки IG, пока владелец явно не попросил захват экрана. **Не** запускать `instagram-mcp-ai login` на localhost без разрешения. Graph token пустой → ручной Reel + verify владельцем.

### TikTok MCP vs CLI

- **OAuth 404 в чате:** авторизуйте `tiktok-social` в **Cursor Settings → MCP** (Reload Window после правки `mcp.json`). См. `docs/tiktok-social-mcp.md`.
- **Постинг шортов:** `./tools/short-clips publish-today --confirm` и `tools/upload_short/` — не `account_user_post_publish` через MCP (ограничение TikTok Social MCP).
- **Сбой постинга / `invalid_grant`:** диагностика refresh → `tiktok_login.py` **только если владелец разрешил localhost OAuth**; иначе сообщить и ждать обновления токена. **Не** тянуть TikTok Studio/Safari на передний план без явной просьбы.
- **Scopes @derfmusic:** **`user.info.basic,video.upload,video.manage`**. Отдельного **`video.publish` нет**. Inbox-draft (`TIKTOK_POST_MODE=draft`) не использовать. Fallback `tiktok_studio_safari.sh` — **не** запускать, если это крадёт фокус; только Cursor Browser в фоне или ручной залив владельцем.

## Browser automation (owner: работаю — только фон)

- **Запрещено** выводить браузер на передний план и забирать фокус: Computer Use (`computer_start_control`, клики/ввод по экрану), `open -a Safari`, `activate`, TikTok Safari/cliclick-скрипты, если они переключают окно. Не открывать диалоги файлов в Safari на переднем плане, пока владелец не попросил явно.
- **Разрешено:** **Cursor Browser** (`cursor-ide-browser`) — отдельная вкладка в фоне (`browser_tabs` → `new` + URL, без перехвата фокуса у владельца). API/CLI (`upload-short`, `publish-today`) — предпочтительно.
- **VK wall schedule (промо):** `brand/promo/scripts/vk-bg-schedule-post.py` + `vk-bg-tab.applescript` (JS в вкладке `derfmusic`, без activate).
- **VK clips (шорты):** при `community_group_token` в env — `python3 tools/upload_short/vk_bg_upload_clip.py <mp4> <caption.json>` (фоновая вкладка Safari, `wallpost=0`). Иначе `upload-short --platform vk` / `publish --platform vk`.

## Rules

- **YouTube:** one Short per anchor (`upload-short` / `publish --platform youtube` once). **Never** a second upload of the same file via Studio as regular «Видео». Playbook: `WAVE-PLAYBOOK.md`.
- British English captions; Russian promo drafts only after owner approval.
- No live post without preview.
- Secrets: `tools/upload_short/README.md`.
- Wave: **same calendar day** — TikTok, YouTube, VK, Instagram for one anchor short (`publish-schedule.yaml`, all offsets `0`). **Next day = new song/clip**, not staggered republication.

### VK — клип, не пост на стене

Пункт волны **VK** = один **клип** в разделе сообщества **Клипы** (веб: **Клипы → Создать** или CLI `upload-short --platform vk`).

**Не делать** без явной просьбы владельца:

- отдельную **запись на стене** (пост в ленте сообщества);
- в форме публикации клипа — **«Показать на главной сообщества»** (клип не должен дублироваться как пост на вкладке «Главная»).

**Можно** при заливке клипа: **«Опубликовать в истории»** (история сообщества) — по умолчанию допустимо вместе с клипом в разделе **Клипы**.

Отдельный русский промо-пост ВК / Telegram — только черновик в чате и публикация после согласования формулировки (как в `agents/derf-shorts-publisher/bot/instructions.md`). Ошибка волны 2026-12-22 (Time of Requital): клип попал на **главную** как пост — так больше не повторять; история при этом ок.

## When catalog is empty

All ranked songs may already be on TikTok, or every plan row is `NEEDS_DECISION` (missing setlist offset). Report `skipped` and top of `rotation` from sync output; do not invent URLs.