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
3. Ranks each upload with **`selection-policy.yaml`**: official owner, mixed/Ionoteka credits, **newer concert dates**, song-scoped over full-show, blocked events removed. **`deprioritized_events`** (Свежесть Фест 2026-12-19) = second queue, not first pick.
4. Builds **`rotation`** = song titles sorted by best source score (fresh + professional first).
5. Caches 24h in `brand/short-clips/.cache/catalog.json`, snapshot in `sources.generated.yaml`.

`propose-daily`, `preview-daily`, and `propose-week` call this automatically. The agent tool `propose_daily_short` runs `sync-catalog` first.

### TikTok de-dupe

Skip any **song already on TikTok** from `ledger.jsonl` (same gallery master family), even if `clip_uid` is new. Propose the **next ranked song** not yet on TikTok.

## Daily owner dialog

```bash
./tools/short-clips sync-catalog --force
./tools/short-clips preview-daily --output-dir /tmp/derf-daily-preview
```

Show the owner **`vertical_mp4` (9:16)** — that is the publishable short. Horizontal listen files are optional.

Then: SEO per platform → explicit approval → `render-set` → `publish_short_wave` preview → `--confirm`.

### TikTok MCP vs CLI

- **OAuth 404 в чате:** авторизуйте `tiktok-social` в **Cursor Settings → MCP** (Reload Window после правки `mcp.json`). См. `docs/tiktok-social-mcp.md`.
- **Постинг шортов:** `./tools/short-clips publish-today --confirm` и `tools/upload_short/` — не `account_user_post_publish` через MCP (ограничение TikTok Social MCP).

## Rules

- British English captions; Russian promo drafts only after owner approval.
- No live post without preview.
- Secrets: `tools/upload_short/README.md`.
- Wave: TikTok → +1 YouTube → +2 VK → +3 Instagram (`publish-schedule.yaml`).

### VK — клип, не пост на стене

Пункт волны **VK** = один **клип** в разделе сообщества **Клипы** (веб: **Клипы → Создать** или CLI `upload-short --platform vk`).

**Не делать** без явной просьбы владельца:

- отдельную **запись на стене** (пост в ленте сообщества);
- в форме публикации клипа — **«Показать на главной сообщества»** (клип не должен дублироваться как пост на вкладке «Главная»).

**Можно** при заливке клипа: **«Опубликовать в истории»** (история сообщества) — по умолчанию допустимо вместе с клипом в разделе **Клипы**.

Отдельный русский промо-пост ВК / Telegram — только черновик в чате и публикация после согласования формулировки (как в `agents/derf-shorts-publisher/bot/instructions.md`). Ошибка волны 2026-12-22 (Time of Requital): клип попал на **главную** как пост — так больше не повторять; история при этом ок.

## When catalog is empty

All ranked songs may already be on TikTok, or every plan row is `NEEDS_DECISION` (missing setlist offset). Report `skipped` and top of `rotation` from sync output; do not invent URLs.