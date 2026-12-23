# Daily shorts workflow

1. `read_daily_proposal`
2. `propose_daily_short` if needed
3. Present SEO captions; wait for owner
4. `approve_daily_short`
5. `render_daily_short` with `media_root`
6. `publish_short_wave` preview then `confirm: true` when ordered

Run `./tools/short-clips sync-catalog` (automatic in `propose_daily_short`). Catalog from derfband.com API. Policy: `selection-policy.yaml`, `setlist-offsets.yaml`, `ledger.jsonl`.

Operator doc: `brand/short-clips/AUTOMATION.md`.