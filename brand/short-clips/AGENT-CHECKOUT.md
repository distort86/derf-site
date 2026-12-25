# Daily shorts: which git branch to use

The publish pipeline (`./tools/short-clips`, `publish-today`, `render-set`, `sync-ledger`, `verify_wave_captions.py`, `brand/promo/scripts/safari-bg-run-js.py`) lives on **`feature/daily-shorts-automation`**, tracking **`origin/feature/daily-shorts-automation`**.

## What went wrong (2025-12-25)

1. Cursor was on **`issue-300`** while the agent ran shorts. Those branches only ship part of `tools/upload_short/` — no `tools/short-clips` wrapper, no `verify_wave_captions.py`, no full `brand/short-clips/short_clips/cli.py`.
2. Local **`git reset --hard`** onto the wrong base replaced the shorts CLI with a stub (`plan` only) and dropped promo Safari helpers.

## Agent rule

Before `preview-daily`, `render-set`, or `publish-today`:

```bash
git fetch origin feature/daily-shorts-automation
git checkout feature/daily-shorts-automation
git merge --ff-only origin/feature/daily-shorts-automation
```

Use **`merge --ff-only`**, not `reset --hard`, unless you intentionally discard local shorts commits.

`./tools/short-clips` exits early when `publish_today.py` is missing.

## Parallel issue work

```bash
git worktree add ../derf-site-issue-300 issue-300
```
