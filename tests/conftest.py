"""Shared fixtures. Tests run against a SEPARATE database (academy_test)."""
import os
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest_asyncio
from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.engine import make_url


def _test_database_url() -> str:
    """TEST_DATABASE_URL if set, else DATABASE_URL from .env with the database renamed."""
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        url = make_url(explicit)
    else:
        base = os.environ.get("DATABASE_URL") or dotenv_values(Path(".env")).get("DATABASE_URL")
        if not base:
            raise RuntimeError("Set TEST_DATABASE_URL or DATABASE_URL in .env")
        url = make_url(base).set(database="academy_test")
    if not (url.database or "").endswith("_test"):
        raise RuntimeError("Refusing to run tests: database name must end with '_test'")
    return url.render_as_string(hide_password=False)


# Must happen BEFORE the app (and its engine) is imported.
os.environ["DATABASE_URL"] = _test_database_url()
os.environ.setdefault("SECRET_KEY", "test-secret-key-" + "x" * 32)

from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.main import app  # noqa: E402
from tests.helpers import API, OWNER, TEACHER  # noqa: E402


@pytest_asyncio.fixture(scope="session", autouse=True)
async def _schema() -> AsyncIterator[None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def _clean_tables() -> AsyncIterator[None]:
    yield
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest_asyncio.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _login(client: httpx.AsyncClient, creds: dict[str, str]) -> dict[str, str]:
    r = await client.post(f"{API}/auth/login", json=creds)
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest_asyncio.fixture
async def owner_headers(client: httpx.AsyncClient) -> dict[str, str]:
    await client.post(f"{API}/auth/register", json=OWNER)  # first user becomes OWNER
    return await _login(client, OWNER)


@pytest_asyncio.fixture
async def teacher_headers(client: httpx.AsyncClient, owner_headers: dict[str, str]) -> dict[str, str]:
    await client.post(f"{API}/auth/register", json=TEACHER, headers=owner_headers)
    return await _login(client, TEACHER)
