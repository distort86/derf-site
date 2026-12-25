from __future__ import annotations

from uuid import uuid4

VISITOR = "11111111-1111-4111-8111-111111111111"
ADMIN = "stats-admin"


def _count(body, key, field, value):
    return next((item["views"] for item in body[key] if item[field] == value), 0)


def _admin_headers(client):
    client.post(
        "/api/v1/auth/register",
        json={"username": ADMIN, "email": "stats-admin@example.com", "password": "secret123"},
    )

    async def promote() -> None:
        from sqlmodel import select

        from app.db.session import AsyncSessionLocal
        from app.models import User

        async with AsyncSessionLocal() as session:
            user = (await session.exec(select(User).where(User.username == ADMIN))).first()
            user.is_superuser = True
            session.add(user)
            await session.commit()

    client.portal.call(promote)
    login = client.post("/api/v1/auth/login", json={"username": ADMIN, "password": "secret123"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _summary(client):
    return client.get("/api/v1/analytics/summary", headers=_admin_headers(client))


def test_page_view_is_counted_without_query_or_full_referrer(client):
    before = _summary(client).json()
    recorded = client.get(
        "/api/v1/analytics/hit",
        params={
            "path": "/shows?ticket=1",
            "lang": "ru",
            "vid": VISITOR,
            "ref": "https://t.me/derf/post?x=1",
        },
    )
    assert recorded.status_code == 204

    body = _summary(client).json()
    assert _count(body, "by_path", "path", "/shows") == _count(before, "by_path", "path", "/shows") + 1
    assert _count(body, "by_lang", "lang", "ru") == _count(before, "by_lang", "lang", "ru") + 1
    assert _count(body, "by_referrer", "host", "t.me") == _count(before, "by_referrer", "host", "t.me") + 1


def test_repeat_view_and_own_site_referrer_collapse(client):
    params = {
        "path": "/music",
        "lang": "en",
        "vid": VISITOR,
        "ref": "https://derfband.com/press",
    }
    before = _summary(client).json()
    assert client.get("/api/v1/analytics/hit", params=params).status_code == 204
    assert client.get("/api/v1/analytics/hit", params=params).status_code == 204

    body = _summary(client).json()
    assert _count(body, "by_path", "path", "/music") == _count(before, "by_path", "path", "/music") + 1
    assert all(item["host"] != "derfband.com" for item in body["by_referrer"])


def test_same_path_in_another_language_is_kept(client):
    visitor = "33333333-3333-4333-8333-333333333333"
    before = _summary(client).json()
    assert client.get("/api/v1/analytics/hit", params={"path": "/press", "lang": "en", "vid": visitor}).status_code == 204
    assert client.get("/api/v1/analytics/hit", params={"path": "/press", "lang": "ru", "vid": visitor}).status_code == 204

    body = _summary(client).json()
    assert _count(body, "by_path", "path", "/press") == _count(before, "by_path", "path", "/press") + 2
    assert _count(body, "by_lang", "lang", "en") >= _count(before, "by_lang", "lang", "en") + 1
    assert _count(body, "by_lang", "lang", "ru") >= _count(before, "by_lang", "lang", "ru") + 1


def test_locale_prefix_is_stored_as_the_page_path(client):
    visitor = "44444444-4444-4444-8444-444444444444"
    response = client.get(
        "/api/v1/analytics/hit",
        params={"path": "/ru/press", "lang": "ru", "vid": visitor},
    )
    assert response.status_code == 204
    paths = {item["path"] for item in _summary(client).json()["by_path"]}
    assert "/press" in paths
    assert "/ru/press" not in paths


def test_follow_up_page_does_not_become_a_direct_visit(client):
    visitor = str(uuid4())
    before = _summary(client).json()
    assert client.get(
        "/api/v1/analytics/hit",
        params={"path": "/", "lang": "en", "vid": visitor, "ref": "https://t.me/derf"},
    ).status_code == 204
    assert client.get(
        "/api/v1/analytics/hit",
        params={"path": "/music", "lang": "en", "vid": visitor},
    ).status_code == 204
    after = _summary(client).json()
    assert after["pageviews"] == before["pageviews"] + 2
    assert after["visitors"] == before["visitors"] + 1
    assert after["direct"] == before["direct"]


def test_cross_site_request_is_not_stored(client):
    before = _summary(client).json()["pageviews"]
    response = client.get(
        "/api/v1/analytics/hit",
        params={"path": "/shows", "vid": "55555555-5555-4555-8555-555555555555"},
        headers={"sec-fetch-site": "cross-site", "referer": "https://evil.example/beacon"},
    )
    assert response.status_code == 204
    after = _summary(client).json()["pageviews"]
    assert after == before


def test_spoofed_forwarded_for_shares_one_bucket(client):
    import app.api.v1.analytics as analytics

    analytics._recent_hits.clear()
    previous = analytics._RATE_LIMIT
    analytics._RATE_LIMIT = 2
    before = _summary(client).json()["pageviews"]
    try:
        for index, address in enumerate(["203.0.113.1", "203.0.113.2", "203.0.113.3"]):
            response = client.get(
                "/api/v1/analytics/hit",
                params={
                    "path": f"/bucket-{index}",
                    "vid": f"99999999-9999-4999-8999-{index:012d}",
                },
                headers={"x-forwarded-for": address, "x-real-ip": address},
            )
            assert response.status_code == 204
        after = _summary(client).json()["pageviews"]
        assert after - before == 2
    finally:
        analytics._RATE_LIMIT = previous
        analytics._recent_hits.clear()


def test_rejects_path_outside_the_site(client):
    response = client.get(
        "/api/v1/analytics/hit",
        params={"path": "https://evil.example/steal", "vid": VISITOR},
    )
    assert response.status_code == 400


def test_summary_requires_an_administrator(client):
    anonymous = client.get("/api/v1/analytics/summary")
    assert anonymous.status_code == 401

    username = f"visitor-{uuid4().hex[:8]}"
    client.post(
        "/api/v1/auth/register",
        json={"username": username, "email": f"{username}@example.com", "password": "secret123"},
    )
    login = client.post("/api/v1/auth/login", json={"username": username, "password": "secret123"})
    denied = client.get(
        "/api/v1/analytics/summary",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert denied.status_code == 403

    allowed = _summary(client)
    assert allowed.status_code == 200
    assert allowed.headers["cache-control"] == "no-store"


def test_bots_are_not_stored(client):
    before = _summary(client).json()["pageviews"]
    response = client.get(
        "/api/v1/analytics/hit",
        params={"path": "/press", "vid": "22222222-2222-4222-8222-222222222222"},
        headers={"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"},
    )
    assert response.status_code == 204
    after = _summary(client).json()["pageviews"]
    assert after == before
