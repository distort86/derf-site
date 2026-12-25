# D.E.R.F. Shorts (Grok Build)

Hosted Agent SDK agent for a **daily Cursor/Grok Build dialog**:

1. Morning cron proposes the best unpublished clip + SEO captions.
2. You open the agent in the playground and approve or adjust.
3. The agent renders (ffmpeg) and publishes to TikTok, YouTube, VK, and Instagram after explicit confirmation.

## Local

```bash
cd agents/derf-shorts-publisher
npm install
python3 -m venv ../../brand/short-clips/.venv
../../brand/short-clips/.venv/bin/pip install -r ../../brand/short-clips/requirements.txt
agent-sdk dev .
```

First message example: **«Что на сегодня по шортсу?»**

## Deploy to Grok Build

1. Commit and push `agents/derf-shorts-publisher` and `brand/short-clips` tooling on the same ref.
2. From this directory: `agent-sdk validate --dir .` then deploy per `agent-sdk-deploy` skill.
3. Configure deployment secrets for `upload-short` (YouTube, TikTok, VK, Instagram).
4. Set hosting egress for platform APIs if required.

## Media

Download VK concert masters to e.g. `~/derf-media/vk/456239141.mp4` and pass that folder as `media_root` when rendering.