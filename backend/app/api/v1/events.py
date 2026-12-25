from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.security import get_current_superuser
from app.crud import get_event_by_id, import_curated_shows_from_json, list_events, seed_default_content, update_event_by_id, upsert_event_record
from app.models import User
from app.schemas import EventCreate, EventRead, EventUpdate

router = APIRouter()


def _translation_map(data: EventCreate | EventUpdate) -> Optional[dict]:
    if not data.translations:
        return None
    return {lang: payload.model_dump(exclude_unset=True) for lang, payload in data.translations.items()}


@router.get('/events', response_model=list[EventRead])
async def get_events(lang: Optional[str] = Query(default=None)):
    return [EventRead(**item) for item in await list_events(lang=lang)]


@router.get('/events/{event_id}', response_model=EventRead)
async def get_event(event_id: int, lang: Optional[str] = Query(default=None)):
    item = await get_event_by_id(event_id, lang=lang)
    if item is None:
        raise HTTPException(status_code=404, detail='Event not found')
    return EventRead(**item)


@router.post('/events', response_model=EventRead)
async def create_event_admin(
    data: EventCreate,
    lang: Optional[str] = Query(default='ru'),
    _: User = Depends(get_current_superuser),
):
    translations = _translation_map(data) or {
        data.lang: {"title": data.title, "description": data.description}
    }
    event = await upsert_event_record(
        start_at=data.start_at,
        venue=data.venue or "",
        city=data.city,
        ticket_url=data.ticket_url,
        source_url=data.source_url,
        directions_url=data.directions_url,
        image_url=data.image_url,
        is_cancelled=data.is_cancelled,
        default_title=data.title,
        translations=translations,
    )
    item = await get_event_by_id(event.id, lang=lang)
    return EventRead(**item)


@router.patch('/events/{event_id}', response_model=EventRead)
async def patch_event_admin(
    event_id: int,
    data: EventUpdate,
    lang: Optional[str] = Query(default='ru'),
    _: User = Depends(get_current_superuser),
):
    updated = await update_event_by_id(
        event_id,
        title=data.title,
        venue=data.venue,
        city=data.city,
        start_at=data.start_at,
        ticket_url=data.ticket_url,
        source_url=data.source_url,
        directions_url=data.directions_url,
        image_url=data.image_url,
        is_cancelled=data.is_cancelled,
        translations=_translation_map(data),
    )
    if updated is None:
        raise HTTPException(status_code=404, detail='Event not found')
    item = await get_event_by_id(event_id, lang=lang)
    return EventRead(**item)


@router.post('/events/import-curated')
async def import_curated_events(_: User = Depends(get_current_superuser)):
    count = await import_curated_shows_from_json()
    return {"imported": count}


@router.post('/events/bulk-add')
async def bulk_add_events():
    await seed_default_content()
    return {"status": "ok"}