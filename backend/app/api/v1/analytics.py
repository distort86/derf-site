from __future__ import annotations

import hashlib
import hmac
import re
import time
from datetime import datetime, timedelta
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func
from sqlmodel import select

from app.core.config import settings
from app.core.security import get_current_superuser
from app.db.session import AsyncSessionLocal
from app.models import PageView, User

router = APIRouter()

_PATH_RE = re.compile(r"^/[A-Za-z0-9/_-]{0,180}$")
_LOCALE_PREFIX = re.compile(r"^/(en|ru)(?=/|$)")
_VID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)
_BOT_RE = re.compile(
    r"bot|spider|crawler|preview|slurp|wget|curl|python-requests|httpx|headless",
    re.IGNORECASE,
)
_OWN_HOSTS = {"derfband.com", "www.derfband.com", "localhost", "127.0.0.1"}
_SKIP_PREFIXES = ("/api", "/_next", "/static", "/media")
_DEDUPE_SECONDS = 5
_RATE_LIMIT = 300
_RATE_WINDOW_SECONDS = 60
_DAILY_CAP = 20000
_RETAIN_DAYS = 90

_recent_hits: dict[str, list[float]] = {}
_pruned = False


def clean_path(raw: str) -> str | None:
    path = (raw or "").strip().split("?", 1)[0].split("#", 1)[0]
    if not path.startswith("/") or ".." in path or "//" in path or len(path) > 180:
        return None
    if path != "/":
        path = path.rstrip("/") or "/"
    path = _LOCALE_PREFIX.sub("", path) or "/"
    if not _PATH_RE.match(path) or _is_untracked(path):
        return None
    return path


def _is_untracked(path: str) -> bool:
    if path == "/media":
        return False
    return path.startswith(_SKIP_PREFIXES)


def referrer_host(raw: str | None) -> str | None:
    if not raw:
        return None
    candidate = raw.strip()
    if "://" not in candidate:
        candidate = f"https://{candidate}"
    host = (urlparse(candidate).hostname or "").lower().rstrip(".")
    if not host or len(host) > 253 or host in _OWN_HOSTS:
        return None
    return host


def _client_key(request: Request) -> str:
    # The live proxy appends the peer address and does not overwrite a
    # client-supplied X-Forwarded-For or X-Real-IP. The socket peer is the
    # only address this process can trust.
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _is_foreign_page(request: Request) -> bool:
    site = (request.headers.get("sec-fetch-site") or "").strip().lower()
    if site != "cross-site":
        return False
    referer = request.headers.get("referer") or ""
    host = (urlparse(referer).hostname or "").lower().rstrip(".")
    return host not in {"localhost", "127.0.0.1"}


def _allow_request(client_key: str) -> bool:
    now = time.monotonic()
    expired = [key for key, stamps in _recent_hits.items() if not stamps or now - stamps[-1] >= _RATE_WINDOW_SECONDS]
    for key in expired:
        _recent_hits.pop(key, None)
    recent = [stamp for stamp in _recent_hits.get(client_key, []) if now - stamp < _RATE_WINDOW_SECONDS]
    if len(recent) >= _RATE_LIMIT:
        _recent_hits[client_key] = recent
        return False
    recent.append(now)
    _recent_hits[client_key] = recent
    return True


def _visitor_id(request: Request, supplied: str) -> str:
    if _VID_RE.match(supplied or ""):
        return supplied.lower()
    material = f"{_client_key(request)}|{request.headers.get('user-agent', '')}"
    digest = hmac.new(settings.SECRET_KEY.encode(), material.encode(), hashlib.sha256)
    return digest.hexdigest()[:32]


def _is_bot(request: Request) -> bool:
    return bool(_BOT_RE.search(request.headers.get("user-agent", "")))


def _scalar(result) -> int:
    value = result.one()
    if isinstance(value, tuple):
        value = value[0]
    return int(value or 0)


def _grouped(result, label: str, limit: int | None = None) -> list[dict[str, int | str]]:
    rows = []
    for row in result.all():
        key, views = row[0], int(row[1])
        if not key:
            continue
        rows.append({label: str(key)[:10] if label == "day" else str(key), "views": views})
    return rows[:limit] if limit else rows


async def _prune_old(session) -> None:
    global _pruned
    if _pruned:
        return
    _pruned = True
    cutoff = datetime.utcnow() - timedelta(days=_RETAIN_DAYS)
    await session.execute(delete(PageView).where(PageView.created_at < cutoff))
    await session.commit()


@router.get("/hit", status_code=204)
async def hit(
    request: Request,
    path: str = Query(""),
    lang: str = Query(""),
    vid: str = Query(""),
    ref: str = Query(""),
) -> Response:
    cleaned = clean_path(path)
    if cleaned is None:
        return Response(status_code=400)
    if _is_bot(request) or _is_foreign_page(request) or not _allow_request(_client_key(request)):
        return Response(status_code=204)

    visitor_id = _visitor_id(request, vid)
    language = lang if lang in {"en", "ru"} else None
    source = referrer_host(ref)
    cutoff = datetime.utcnow() - timedelta(seconds=_DEDUPE_SECONDS)
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    async with AsyncSessionLocal() as session:
        await _prune_old(session)
        today_count = _scalar(
            await session.exec(select(func.count(PageView.id)).where(PageView.created_at >= today))
        )
        if today_count >= _DAILY_CAP:
            return Response(status_code=204)
        existing = await session.exec(
            select(PageView).where(
                PageView.visitor_id == visitor_id,
                PageView.path == cleaned,
                PageView.lang == language,
                PageView.created_at >= cutoff,
            )
        )
        if existing.first():
            return Response(status_code=204)
        session.add(
            PageView(
                path=cleaned,
                lang=language,
                referrer_host=source,
                visitor_id=visitor_id,
            )
        )
        await session.commit()
    return Response(status_code=204)


@router.get("/summary")
async def summary(
    days: int = Query(30, ge=1, le=90),
    _: User = Depends(get_current_superuser),
) -> JSONResponse:
    since = datetime.utcnow() - timedelta(days=days)
    window = PageView.created_at >= since
    sourced = (
        select(PageView.visitor_id)
        .where(window, PageView.referrer_host.is_not(None))
        .distinct()
    )
    async with AsyncSessionLocal() as session:
        pageviews = _scalar(await session.exec(select(func.count(PageView.id)).where(window)))
        visitors = _scalar(
            await session.exec(select(func.count(func.distinct(PageView.visitor_id))).where(window))
        )
        direct = _scalar(
            await session.exec(
                select(func.count(func.distinct(PageView.visitor_id))).where(
                    window,
                    PageView.visitor_id.not_in(sourced),
                )
            )
        )
        by_path = _grouped(
            await session.exec(
                select(PageView.path, func.count(PageView.id))
                .where(window)
                .group_by(PageView.path)
                .order_by(func.count(PageView.id).desc(), PageView.path)
                .limit(15)
            ),
            "path",
        )
        by_lang = _grouped(
            await session.exec(
                select(PageView.lang, func.count(PageView.id))
                .where(window)
                .group_by(PageView.lang)
                .order_by(func.count(PageView.id).desc(), PageView.lang)
            ),
            "lang",
        )
        by_referrer = _grouped(
            await session.exec(
                select(PageView.referrer_host, func.count(PageView.id))
                .where(window, PageView.referrer_host.is_not(None))
                .group_by(PageView.referrer_host)
                .order_by(func.count(PageView.id).desc(), PageView.referrer_host)
                .limit(10)
            ),
            "host",
        )
        by_day_rows = (
            await session.exec(
                select(
                    func.date(PageView.created_at),
                    func.count(PageView.id),
                    func.count(func.distinct(PageView.visitor_id)),
                )
                .where(window)
                .group_by(func.date(PageView.created_at))
                .order_by(func.date(PageView.created_at))
            )
        ).all()

    return JSONResponse(
        {
            "days": days,
            "pageviews": pageviews,
            "visitors": visitors,
            "direct": direct,
            "by_path": by_path,
            "by_lang": by_lang,
            "by_referrer": by_referrer,
            "by_day": [
                {"day": str(row[0])[:10], "views": int(row[1]), "visitors": int(row[2])}
                for row in by_day_rows
                if row[0]
            ],
        },
        headers={"Cache-Control": "no-store"},
    )
