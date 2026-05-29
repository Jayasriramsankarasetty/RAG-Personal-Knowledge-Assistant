"""
Shared pytest fixtures.
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.dependencies import get_db
from app.db.session import Base
from app.main import app

# ── Shared in-memory SQLite DB ─────────────────────────────────────────────────
TEST_DB = "sqlite+aiosqlite:///./test_shared.db"
_engine = create_async_engine(TEST_DB, echo=False)
_SessionLocal = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


async def _override_db():
    async with _SessionLocal() as s:
        try:
            yield s
            await s.commit()
        except Exception:
            await s.rollback()
            raise


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest_asyncio.fixture(autouse=True)
async def reset_db():
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app.dependency_overrides[get_db] = _override_db
    yield
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def user_and_token(client):
    """Register a user and return (user_data, access_token)."""
    resp = await client.post("/api/auth/register", json={
        "email": "fixture@example.com",
        "username": "fixtureuser",
        "password": "password123",
        "full_name": "Fixture User",
    })
    data = resp.json()
    return data["user"], data["access_token"]


@pytest_asyncio.fixture
async def auth_headers(user_and_token):
    _, token = user_and_token
    return {"Authorization": f"Bearer {token}"}
