# Shorts automation (selection → render → wave publish)

This directory holds the **recipe** for D.E.R.F. vertical clips. Masters stay off-repo under an operator media root (for example `~/derf-media/vk/` with files named `456239141.mp4`).

One-time Python env (PyYAML):

```bash
python3 -m venv brand/short-clips/.venv
brand/short-clips/.venv/bin/pip install -r brand/short-clips/requirements.txt
```

`./tools/short-clips` prefers that venv automatically.

## Daily loop (maximum automation)

1. **Propose the week** (run once per week, or when the schedule is empty):

   ```bash
   ./tools/short-clips propose-week --week-start 2026-12-22
   ```

   Writes `schedule.generated.yaml` with wave tasks: **day D → all platforms** (TikTok, YouTube Shorts, VK Clips, Instagram Reels). **Day D+1 → a new anchor short**, not the previous day’s clip on another platform.

2. **Plan one day** when a row needs human approval (optional):

   ```bash
   ./tools/short-clips plan --candidates brand/short-clips/examples/one-song.yaml --output /tmp/plan.yaml
   ```

   Set `approved: true` on rows you accept.

3. **Download masters** (operator; `yt-dlp` or VK export) into `media_root`.

4. **Render** (each approved row → vertical `out/NN-song.mp4` plus Instagram **1:1** `out/NN-song-ig-square.mp4`):

   ```bash
   ./tools/short-clips render-set --plan /tmp/plan.yaml --output-dir /tmp/derf-short-clips/2026-12-22/2026-12-22 --media-root ~/derf-media/vk
   ```

5. **Publish today** (preview without flags; live with `--confirm`):

   ```bash
   ./tools/short-clips publish-today --date 2026-12-22
   ./tools/short-clips publish-today --date 2026-12-22 --confirm
   ```

6. **Verify captions** on every platform URL (before ledger):

   ```bash
   PYTHONPATH=tools python3 tools/upload_short/verify_wave_captions.py \
     --set-dir /tmp/derf-short-clips/2026-12-22/2026-12-22
   ```

   If Instagram text is wrong: `tools/upload_short/instagram_safari_edit.py` (logged-in Safari, response caption must match) or owner manual edit.

   **TikTok:** operator sets **cover** and checks **review / visibility** in TikTok Studio; agent may audit **views** and **For You** via `tiktok-social` MCP (`WAVE-PLAYBOOK.md`).

7. **Sync ledger** after verify passes (or owner confirms manual IG fix):

   ```bash
   ./tools/short-clips sync-ledger --set-dir /tmp/derf-short-clips/2026-12-22/2026-12-22
   ```

`ledger.jsonl` is the cross-platform memory: do not republish the same `clip_uid` on TikTok.

## Files

| File | Role |
| --- | --- |
| `selection-policy.yaml` | Source ranking, blocked events, in-point strategies |
| `setlist-offsets.yaml` | Curated `start_sec` for issue #96 and full shows |
| `sources.yaml` | Catalog settings only (`catalog.auto: true`) — candidates come from the site API |
| `.cache/catalog.json` | Ranked VK/YouTube candidates (refreshed daily) |
| `sources.generated.yaml` | Human-readable snapshot after `sync-catalog` |
| `publish-schedule.yaml` | Wave offsets and set directory template |
| `ledger.jsonl` | Published `clip_uid` / platform / URL |
| `schedule.generated.yaml` | Output of `propose-week` |

Publishing APIs and secrets: `tools/upload_short/README.md` and `docs/short-clips-publish.md`.

Wave checklist (YouTube one Short, VK/IG rules, background browser): `.cursor/skills/derf-short-publish/WAVE-PLAYBOOK.md`.

Russian promo copy for VK or Telegram stays a **draft** until the band owner approves the exact wording.