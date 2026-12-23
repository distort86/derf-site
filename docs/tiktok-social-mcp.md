# TikTok Social MCP (Cursor) — OAuth 404 и публикация шортов

## Сервер в `mcp.json`

Канонический URL (без завершающего `/`):

```json
"tiktok-social": {
  "type": "streamable-http",
  "url": "https://business-api.tiktok.com/open_mcp/tt-ads-mcp-organic-social"
}
```

Глобально: `~/.cursor/mcp.json`. После правки — **Developer: Reload Window**, затем авторизация заново.

## Если OAuth открывается в 404

Частые причины:

1. **Авторизация из Agent-чата (`mcp_auth`)** на облачном хосте — редирект может не совпасть с тем, что ждёт TikTok. Надёжнее: **Cursor → Settings → MCP → `tiktok-social` → Login / Authenticate** в десктопном приложении.
2. **Неверный transport** — для удалённого TikTok Social нужен `streamable-http`, не legacy SSE по умолчанию.
3. **Перепутан сервер** — для рекламы (`tt-ads-mcp-flat` / `tt-ads-mcp-layer`) другой OAuth, чем для organic (`tt-ads-mcp-organic-social`). Токен одного пути не работает на другом.
4. **Вход не в тот аккаунт** — для organic нужен **TikTok-аккаунт @derfmusic**, не только TikTok Ads Manager.

Официальная инструкция: [Connect a ready-made agent to TikTok Social MCP Server](https://business-api.tiktok.com/portal/docs/how-to-connect-a-ready-made-agent-to-tiktok-social-mcp-server-as-an-advertiser/v1.3).

Redirect URI, которые Cursor регистрирует при DCR (если TikTok спросит вручную):

- Desktop: `http://localhost:8787/callback`
- Web / Agents: `https://www.cursor.com/agents/mcp/oauth/callback`

## Публикация видео — не через MCP

У TikTok Social MCP **стандартный OAuth MCP не включает** надёжную публикацию (`account_user_post_publish` / `account_user_photo_publish`). Для шортов D.E.R.F. используйте CLI:

```bash
./tools/short-clips publish-today --date YYYY-MM-DD --confirm
```

Секреты Content Posting API: `tools/upload_short/README.md` (`TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN`, опционально `TIKTOK_TOKEN_FILE`).

MCP Social подходит для **аналитики, комментариев, трендов** — не как основной канал постинга шортов.