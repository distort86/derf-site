# D.E.R.F. Backend

The running site is `/var/www/derf-site` on derfband.com. Update it with the `scp` and `ssh` commands in the repository README. Do not run this file on that server. The steps below are for a local backend only.

1. Put the backend in a working directory.
2. Create Python venv and install requirements:
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt

3. Create .env from .env.example and fill values.
4. Create Postgres DB and user, then initialize tables:
   python -c "from app.db.session import init_db; import asyncio; asyncio.run(init_db())"

5. On the local machine, start uvicorn for a test:
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 4

6. On the local machine, proxy that process from nginx. Do not install a `listen 80` server on derfband.com.

## Concerts (events)

Public: `GET /api/v1/events`, `GET /api/v1/events/{id}`, home block `upcoming_events`.

**Without code changes:** sign in as administrator (`is_superuser`), then:

- `POST /api/v1/events` — create or replace by `(start_at, venue)` with `translations` for `ru` / `en`
- `PATCH /api/v1/events/{id}` — update fields
- `POST /api/v1/events/import-curated` — merge rows from `backend/data/shows_curated.json` (bootstrap / git deploy)

Poster paths are site static URLs, e.g. `/assets/gallery/photos/…` under `frontend/public/`.