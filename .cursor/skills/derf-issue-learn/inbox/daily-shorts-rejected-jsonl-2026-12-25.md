# Daily shorts rejected-clips persistence
- Outcome: NO_PULL_REQUEST — restored `rejected-clips.jsonl` after owner complaint 25.12
- Miss: rejections from 23–24.12 session lived only in WIP; file never committed → propose repeated `9308e1043e5b08b3`
- Evidence: `git show feature/daily-shorts-automation:brand/short-clips/rejected-clips.jsonl` fatal; user «тот же фрагмент… отсеяли вчера»
- Proposed rule: after every owner preview rejection, update and **commit** `brand/short-clips/rejected-clips.jsonl` before the next `propose-daily`
- folded: 2026-12-25 → `lessons.md`, `derf-short-publish/SKILL.md`