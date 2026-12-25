---
name: derf-short-publish
description: >-
  Daily D.E.R.F. shorts: auto-sync official video catalog from derfband.com,
  rank by recency/production, propose vertical preview, owner approval, publish wave.
  Grok Build agent D.E.R.F. Shorts or ./tools/short-clips CLI.
---

# D.E.R.F. short publish

**Agent:** `agents/derf-shorts-publisher` (**D.E.R.F. Shorts**). **CLI:** `./tools/short-clips` from repo root.

## Migration: API-first (primary path)

**Direction:** постепенно убирать Safari / TikTok Studio / Computer Use как *основной* способ залива. Целевой стек:

| Слой | Когда |
| --- | --- |
| **CLI** (`./tools/short-clips`, `tools/upload_short/upload-short`) | Волна: render → publish → `ledger.jsonl`, `captions.json`, guards |
| **MCP** | Чтение и метрики всегда; **write** (пост Reel, комментарии) — с `preview`/`apply` и явным «да» владельца |
| **Safari / Studio / UI** | **Fallback only** — после сбоя API/MCP или там, где API нет; каждый такой прогон → `derf-issue-learn` при повторяемой боли |

**Порядок попыток на платформу (волна):**

1. **YouTube** — `upload-short --platform youtube` / `publish --platform youtube` (OAuth refresh). MCP YouTube — не primary (дублирует CLI без выигрыша для ledger).
2. **TikTok** — `upload-short` / `publish-today` (Content Posting API: `video.upload`, `video.manage`). **`tiktok-social` MCP** — после залива: `account_user_post_list_get`, не `account_user_post_publish` (нужен публичный верифицированный `video_url`, нет Studio cover/review). Studio — только чеклист оператора (`WAVE-PLAYBOOK.md`).
3. **VK клипы** — `upload-short --platform vk` или `vk_bg_upload_clip.py` (user token в Safari вкладке, **не** community key). **VK MCP** (community token) — wall/stories, **не** `shortVideo.*`.
4. **Instagram** — при валидном `IG_ACCESS_TOKEN` и `doctor` OK: **`instagram_post_reel`** / Graph через `upload-short --platform instagram` (`IG_WRITE_MODE=apply` или tool `apply:true`). MCP/CLI для поста; Safari — fallback. **Правка caption** у уже опубликованного Reel — Graph/MCP **нет** → перезалив через API или ≤2 попытки `instagram_safari_edit.py`, дальше владелец.

**Запрещено** расширять Safari-автоматизацию, пока не зафиксирован один провал API с логом. **Разрешено** параллельно экспериментировать с MCP publish (например TikTok) вне волны — отдельный anchor, запись в lessons, не менять primary до успеха.

См. `WAVE-PLAYBOOK.md` § API-first ladder, `docs/tiktok-social-mcp.md`.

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

Failed owner previews go to **`brand/short-clips/rejected-clips.jsonl`** as one **window** (`clip_uid`) — default: `propose-daily` tries another in-point on the **same** `source_url`. Whole **take** only when the owner явно отверг всю запись: `reject_scope: song_on_source` + `source_url` + `song`. **Commit this file to git** after every owner rejection (`song_rotation_skip` / `song_on_source` included); local-only rows are lost on branch switches and the agent will re-propose dead windows (e.g. Over'n'Over Ionoteka 37 s). Before `propose-daily` on a new day, read the tail of `rejected-clips.jsonl` — not chat memory alone.

## Daily owner dialog

```bash
./tools/short-clips sync-catalog --force
./tools/short-clips preview-daily --output-dir /tmp/derf-daily-preview
```

Show the owner **`vertical_mp4` (9:16)** — that is the publishable short. Horizontal listen files are optional.

Then: SEO per platform → **explicit approval** → `render-set` → `publish_short_wave` preview → `--confirm`.

### What is not approval

Requests such as «пора делать следующий шорт», «продолжай автоматизацию», or «когда будет следующий шорт» mean **continue the funnel** (`sync-catalog` → `preview-daily` → present in chat)—**not** live publish. The agent must **not** set `approved: true` in `daily-plan.yaml`. If `preview-daily` returns `NEEDS_DECISION` or «preview grid required», stop until the owner picks a window or another take. `render-set`, `publish-today --confirm`, and MCP writes run only after an explicit owner phrase on **this** anchor (`публикуй`, `ок этот ролик`, `да, N с`, …) matching the shown `clip_uid`. Yesterday’s or another platform’s approval **does not** carry over.

### Song title vs audio (full-show masters)

The **`song`** field on a daily anchor is never inferred from an energy hook on an unmapped full-concert VK file. Eligibility requires a gallery `song` label or a row in **`setlist-offsets.yaml`** for that `(source_url, song)`. If `propose-daily` would cut a full show without such a mapping, skip that rotation title and try the next—do not label the MP4 after rotation alone (e.g. Over'n'Over on `456239147` while the audio is **Vollständig** @ 140 s).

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
- **Постинг шортов (primary):** `./tools/short-clips publish-today --confirm` и `tools/upload_short/` (API). **`account_user_post_publish` в MCP** — не primary (публичный URL, согласия, нет Studio); см. § Migration: API-first.
- **Сбой постинга / `invalid_grant`:** диагностика refresh → `tiktok_login.py` **только если владелец разрешил localhost OAuth**; иначе сообщить и ждать обновления токена. **Не** тянуть TikTok Studio/Safari на передний план без явной просьбы.
- **После TikTok (Studio или CLI):** оператор — cover + visibility + review в Studio (`WAVE-PLAYBOOK.md`); агент — `account_user_post_list_get` через **`tiktok-social` MCP** (views, `impression_sources`), не путать с `tiktok-for-business` / `tiktok-discovery`.
- **Scopes @derfmusic:** **`user.info.basic,video.upload,video.manage`**. Отдельного **`video.publish` нет**. Inbox-draft (`TIKTOK_POST_MODE=draft`) не использовать. Fallback `tiktok_studio_safari.sh` — **не** запускать, если это крадёт фокус; только Cursor Browser в фоне или ручной залив владельцем.

## Browser automation (owner: работаю — только фон)

- **Запрещено** выводить браузер на передний план и забирать фокус: Computer Use (`computer_start_control`, клики/ввод по экрану), `open -a Safari`, `activate`, TikTok Safari/cliclick-скрипты, если они переключают окно. Не открывать диалоги файлов в Safari на переднем плане, пока владелец не попросил явно.
- **Разрешено:** **Cursor Browser** (`cursor-ide-browser`) — отдельная вкладка в фоне (`browser_tabs` → `new` + URL, без перехвата фокуса у владельца). **Предпочтительно:** API/CLI и MCP write после согласования; браузер — fallback или промо не-волны.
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