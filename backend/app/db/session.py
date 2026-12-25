from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

from app import models
from app.core.config import settings

engine = create_async_engine(str(settings.DATABASE_URL), echo=False, future=True)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

_EVENT_OPTIONAL_COLUMNS = (
    ("directions_url", "TEXT"),
    ("image_url", "TEXT"),
)


def _ensure_event_columns(sync_conn) -> None:
    if not inspect(sync_conn).has_table("event"):
        return
    existing = {column["name"] for column in inspect(sync_conn).get_columns("event")}
    for name, sql_type in _EVENT_OPTIONAL_COLUMNS:
        if name in existing:
            continue
        sync_conn.execute(text(f"ALTER TABLE event ADD COLUMN {name} {sql_type}"))


async def init_db():
    # Create tables if they don't exist (for dev/testing). In prod use alembic migrations.
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
        await conn.run_sync(_ensure_event_columns)
