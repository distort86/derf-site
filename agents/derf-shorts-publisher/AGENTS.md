# derf-shorts-publisher

Grok Build agent for daily D.E.R.F. concert shorts. Prompt: `bot/instructions.md`.

```bash
cd agents/derf-shorts-publisher
npm install
agent-sdk validate --dir .
agent-sdk dev
```

Playground opens from `dev` output. Schedule `daily-prep` runs `propose_daily_short` at 07:00 UTC.

Deploy: `agent-sdk deploy --dir .` after push to GitHub (see deploy skill).

Requires repo checkout on the host, `brand/short-clips/.venv`, ffmpeg for render, and upload secrets for live publish.