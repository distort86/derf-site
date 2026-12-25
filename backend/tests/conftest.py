from __future__ import annotations

import importlib
import os
import tempfile
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

# Coverage imports the application while pytest starts, before any fixture runs.
# The engine is created at that import, so the test database URL has to be set
# here. Setting it inside the fixture is too late: the process then tries
# PostgreSQL on port 5432, which CI does not run.
_TEST_ROOT = Path(tempfile.mkdtemp(prefix="derf-tests-"))
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_ROOT / 'test.db'}"
os.environ["MEDIA_ROOT"] = str(_TEST_ROOT / "media")
os.environ["STATIC_ROOT"] = str(_TEST_ROOT / "static")
os.environ["SECRET_KEY"] = "test-secret-key"


@pytest.fixture(scope="session")
def client():
    main_module = importlib.import_module("app.main")
    with TestClient(main_module.app) as test_client:
        yield test_client


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def jpeg_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (8, 8), color=(20, 40, 60)).save(buffer, format="JPEG")
    return buffer.getvalue()


def register_user(client, username: str, password: str = "secret123", email: str | None = None) -> None:
    payload = {"username": username, "password": password, "email": email or f"{username}@example.com"}
    client.post("/api/v1/auth/register", json=payload)


def login_token(client, username: str, password: str = "secret123") -> str:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def promote_superuser(client, username: str) -> None:
    async def promote() -> None:
        from sqlmodel import select

        from app.db.session import AsyncSessionLocal
        from app.models import User

        async with AsyncSessionLocal() as session:
            user = (await session.exec(select(User).where(User.username == username))).first()
            user.is_superuser = True
            session.add(user)
            await session.commit()

    client.portal.call(promote)


@pytest.fixture
def admin_headers(client):
    username = "catalog-admin"
    register_user(client, username)
    promote_superuser(client, username)
    return auth_headers(login_token(client, username))


@pytest.fixture
def user_headers(client):
    from uuid import uuid4

    username = f"member-{uuid4().hex[:8]}"
    register_user(client, username)
    return auth_headers(login_token(client, username))
