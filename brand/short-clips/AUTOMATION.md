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

   Writes `schedule.generated.yaml` with wave tasks: day D → TikTok, D+1 → YouTube Shorts, D+2 → VK Clips, D+3 → Instagram Reels.

2. **Plan one day** when a row needs human approval (optional):

   ```bash
   ./tools/short-clips plan --candidates brand/short-clips/examples/one-song.yaml --output /tmp/plan.yaml
   ```

   Set `approved: true` on rows you accept.

3. **Download masters** (operator; `yt-dlp` or VK export) into `media_root`.

4. **Render**:

   ```bash
   ./tools/short-clips render-set --plan /tmp/plan.yaml --output-dir /tmp/derf-short-clips/2026-12-22/2026-12-22 --media-root ~/derf-media/vk
   ```

5. **Publish today** (preview without flags; live with `--confirm`):

   ```bash
   ./tools/short-clips publish-today --date 2026-12-22
   ./tools/short-clips publish-today --date 2026-12-22 --confirm
   ```

6. **Sync ledger** after each set:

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

Russian promo copy for VK or Telegram stays a **draft** until the band owner approves the exact wording.