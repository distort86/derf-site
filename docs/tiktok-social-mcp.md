# TikTok Social MCP (Cursor) — OAuth 404 и публикация шортов

## Два разных TikTok MCP (не путать)

| В Cursor / `mcp.json` | URL (хвост пути) | Зачем | Login |
| --- | --- | --- | --- |
| **`tiktok-for-business`** (плагин *TikTok for Business*) | `tt-ads-mcp-layer` | Реклама: кампании, кабинеты, отчёты Ads | TikTok for Business / Ads |
| **`tiktok-social`** (ручная запись в `mcp.json`) | `tt-ads-mcp-organic-social` | Organic: свой профиль @derfmusic, комментарии, соц. аналитика | **Аккаунт @derfmusic** |

Login на **`tiktok-for-business`** **не подключает** organic MCP. Нужен отдельный сервер **`tiktok-social`** и отдельный Login (если он есть в списке MCP).

Отдельно: **`tiktok-discovery`** — локальный Python (тренды/поиск), не привязан к @derfmusic.

## Сервер organic в `mcp.json`

Канонический URL (без завершающего `/`):

```json
"tiktok-social": {
  "type": "http",
  "url": "https://business-api.tiktok.com/open_mcp/tt-ads-mcp-organic-social"
}
```

Если сервер не появляется в Settings → MCP, попробуйте `"type": "streamable-http"` (как в старых сборках Cursor). Плагин TikTok for Business использует `"type": "http"`.

Глобально: `~/.cursor/mcp.json`. Плагин **не заменяет** `tiktok-social` — при установленном плагине в файле могут быть **оба**.

После правки — **Developer: Reload Window**, затем **Settings → MCP → `tiktok-social` → Login** (не только `tiktok-for-business`).

### Агент «не видит» `tiktok-social`

В чате namespace `tiktok-social` появляется только если сервер **зелёный** в Settings → MCP. Если в списке только `tiktok-for-business`, organic не подключён: правьте `mcp.json`, Reload, Login у **`tiktok-social`**. Ответ другой сессии про «в конфиге есть, в чате нет» означает именно это.

## Если OAuth открывается в 404

Частые причины:

1. **Авторизация из Agent-чата (`mcp_auth`)** на облачном хосте — редирект может не совпасть с тем, что ждёт TikTok. Надёжнее: **Cursor → Settings → MCP → `tiktok-social` → Login / Authenticate** в десктопном приложении.
2. **Неверный transport** — попробуйте `"type": "http"` или `"streamable-http"` (см. таблицу выше).
3. **Перепутан сервер** — Login на **`tiktok-for-business`** не даёт organic tools; нужен **`tiktok-social`** (`tt-ads-mcp-organic-social`).
4. **Вход не в тот аккаунт** — для organic нужен **TikTok-аккаунт @derfmusic**, не только TikTok Ads Manager.

Официальная инструкция: [Connect a ready-made agent to TikTok Social MCP Server](https://business-api.tiktok.com/portal/docs/how-to-connect-a-ready-made-agent-to-tiktok-social-mcp-server-as-an-advertiser/v1.3).

Redirect URI, которые Cursor регистрирует при DCR (если TikTok спросит вручную):

- Desktop: `http://localhost:8787/callback`
- Web / Agents: `https://www.cursor.com/agents/mcp/oauth/callback`

## Публикация видео — не через MCP (primary)

Политика волны: **API-first** — см. `.cursor/skills/derf-short-publish/SKILL.md` § Migration: API-first и `WAVE-PLAYBOOK.md` § API-first ladder.

У TikTok Social MCP публикация (`account_user_post_publish`) **не primary**: нужен публичный верифицированный `video_url`, жёсткий consent-flow, нет Studio cover/review. Для шортов D.E.R.F. используйте CLI:

```bash
./tools/short-clips publish-today --date YYYY-MM-DD --confirm
```

Секреты Content Posting API: `tools/upload_short/README.md` (`TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN`, опционально `TIKTOK_TOKEN_FILE`).

MCP Social подходит для **аналитики, комментариев, трендов** — не как основной канал постинга шортов.

## После залива шорта — что проверить через MCP

Когда `tiktok-social` подключён и залогинен как **@derfmusic**:

1. `account_user_post_list_get` с `filters.video_ids` = id из `ledger.jsonl` и полями  
   `item_id`, `caption`, `video_views`, `reach`, `likes`, `impression_sources`, `thumbnail_url`.
2. Сравнить с предыдущим роликом волны: если вчера **~99% For You** и сотни `video_views`, а сегодня **0% For You** и 0 views — эскалировать оператору (Studio: review, visibility, cover, sound).
3. **Не заменяет Studio:** статус **Under review**, приватность **конкретного** поста, предупреждения по звуку, выбор обложки в редакторе — в organic MCP **нет**; см. `WAVE-PLAYBOOK.md` (TikTok → After publish).

`account_user_publish_status_get` работает с `share_id` после **MCP publish**, не с `item_id` из Studio.