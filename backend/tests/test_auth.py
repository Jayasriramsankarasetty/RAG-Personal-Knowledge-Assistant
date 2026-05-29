"""
Auth API tests using httpx AsyncClient.
"""
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.dependencies import get_db
from app.db.session import Base
from app.main import app

# ── In-memory SQLite for tests ─────────────────────────────────────────────────
TEST_DB_URL = "sqlite+aiosqlite:///./test.db"

test_engine = create_async_engine(TEST_DB_URL, echo=False)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


async def override_get_db():
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@pytest.fixture(autouse=True)
async def setup_db():
    """Create tables before each test, drop after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app.dependency_overrides[get_db] = override_get_db
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    app.dependency_overrides.clear()


@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.fixture
async def registered_user(client):
    resp = await client.post("/api/auth/register", json={
        "email": "test@example.com",
        "username": "testuser",
        "password": "password123",
        "full_name": "Test User",
    })
    return resp.json()


class TestRegister:
    async def test_register_success(self, client):
        resp = await client.post("/api/auth/register", json={
            "email": "new@example.com",
            "username": "newuser",
            "password": "password123",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["user"]["email"] == "new@example.com"

    async def test_register_duplicate_email(self, client, registered_user):
        resp = await client.post("/api/auth/register", json={
            "email": "test@example.com",
            "username": "different",
            "password": "password123",
        })
        assert resp.status_code == 409

    async def test_register_duplicate_username(self, client, registered_user):
        resp = await client.post("/api/auth/register", json={
            "email": "other@example.com",
            "username": "testuser",
            "password": "password123",
        })
        assert resp.status_code == 409

    async def test_register_short_password(self, client):
        resp = await client.post("/api/auth/register", json={
            "email": "x@x.com", "username": "xuser", "password": "short",
        })
        assert resp.status_code == 422


class TestLogin:
    async def test_login_success(self, client, registered_user):
        resp = await client.post("/api/auth/login", json={
            "email": "test@example.com", "password": "password123",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_wrong_password(self, client, registered_user):
        resp = await client.post("/api/auth/login", json={
            "email": "test@example.com", "password": "wrongpassword",
        })
        assert resp.status_code == 401

    async def test_login_unknown_email(self, client):
        resp = await client.post("/api/auth/login", json={
            "email": "nobody@example.com", "password": "password123",
        })
        assert resp.status_code == 401


class TestMe:
    async def test_me_authenticated(self, client, registered_user):
        token = registered_user["access_token"]
        resp = await client.get("/api/auth/me",
                                headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert resp.json()["email"] == "test@example.com"

    async def test_me_no_token(self, client):
        resp = await client.get("/api/auth/me")
        assert resp.status_code == 403

    async def test_me_invalid_token(self, client):
        resp = await client.get("/api/auth/me",
                                headers={"Authorization": "Bearer invalid.token.here"})
        assert resp.status_code == 401
