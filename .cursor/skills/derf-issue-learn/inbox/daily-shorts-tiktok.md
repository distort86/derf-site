# Daily shorts (TikTok automation)
- folded: 2026-12-24 → `WAVE-PLAYBOOK.md`, `lessons.md`
- Owner 2026-12-24: **YouTube wave = один Short, без второго залива того же файла как обычное «Видео»** (Memory duplicate). `#Shorts` в описании; guard в `upload_short.wave_guards`.
- Outcome: publish-today failed; owner rejected manual Studio handoff
- Miss: skill did not require token repair (`tiktok_login.py`) before asking the owner to upload by hand
- Evidence: refresh HTTP 200 with `error=invalid_grant`, `error_description=Refresh token is invalid or expired`
- Proposed rule: On any TikTok upload failure, diagnose OAuth refresh, run `tiktok_login.py`, retry CLI publish — never default to TikTok Studio unless the owner explicitly forbids API OAuth.
- Addendum (owner 2026-12-23): **No `video.publish` scope on D.E.R.F. tokens** — do not document or chase that scope; Direct Post uses `video.upload`.
- Verified 2026-12-23 (Memory): Studio path via **Computer Use + Safari** (file picker → `ig-upload-only/01-memory.mp4` or copy render there) succeeds when API refresh is `invalid_grant`. Post confirmed on Studio Posts list; ledger `7722424791436659990`.
- Proposed rule: Before caption entry in Studio, **clear** default filename text in description (`set_value` on combobox) — partial typing left `01-memory` prefix on the live post.
- Owner 2026-12-23: **волна = один календарный день на все платформы**; **следующий день = новый якорный шорт**, не «догоняющий» пост старого клипа. Offsets в `publish-schedule.yaml` → все `0`.
- Owner 2026-12-23: **`tiktok_login.py` + проверка CLI** — после полной волны дня (все платформы), не между ними.
- Owner 2026-12-23: **не поднимать localhost OAuth** (`instagram-mcp-ai login` на `127.0.0.1:8723`, TikTok 8765 только если владелец явно согласен) — ломает сеть. IG/VK: веб-кабинет в Safari/Cursor Browser или ручная вставка токена в `upload-short.env`, без слушателей.
- Owner 2026-12-23: **для Instagram — квадратные версии** (1:1, `*-ig-square.mp4` из `render-set`); 9:16 только для TikTok/YouTube/VK и превью владельцу.
- Owner 2026-12-23: **все браузерные шаги — только в фоне**; не Computer Use / не выводить Safari на передний план, пока владелец работает. Cursor Browser (фоновая вкладка) или `vk-bg-*` (JS без activate); иначе CLI или ручной залив + ledger по URL.
<<<<<<< HEAD
- Owner 2026-12-23: **IG Reels Safari-автоматизация не поставлена** (create/select → Chris Shelley; derf.band — через Post из ленты; диалог «New reel» закрыт при смене фокуса). Пока developer pending или при сбое — **владелец вручную**; агент только ledger по URL.
=======
- Owner 2026-12-23: **IG Reels Safari-автоматизация не поставлена** (create/select → Chris Shelley; derf.band — через Post из ленты; диалог «New reel» закрыт при смене фокуса). Пока developer pending или при сбое — **владелец вручную**; агент только ledger по URL.
- folded: 2026-12-25 → `lessons.md`, `derf-short-publish/SKILL.md` § What is not approval — см. `inbox/daily-shorts-owner-approval-2026-12-25.md`
>>>>>>> 55916e8a (Record daily-shorts owner approval gate after unauthorized 2025-12-25 publish.)
