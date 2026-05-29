"""
Document API endpoint tests.
"""
import io
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from unittest.mock import patch, AsyncMock

from app.core.dependencies import get_db
from app.db.session import Base
from app.main import app

TEST_DB_URL = "sqlite+aiosqlite:///./test_docs.db"
test_engine = create_async_engine(TEST_DB_URL, echo=False)
TestSession = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


async def override_get_db():
    async with TestSession() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@pytest.fixture(autouse=True)
async def setup_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app.dependency_overrides[get_db] = override_get_db
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    app.dependency_overrides.clear()


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_headers(client):
    """Register + login, return Authorization headers."""
    await client.post("/api/auth/register", json={
        "email": "doctest@example.com",
        "username": "docuser",
        "password": "password123",
    })
    resp = await client.post("/api/auth/login", json={
        "email": "doctest@example.com",
        "password": "password123",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestDocumentUpload:
    async def test_upload_txt(self, client, auth_headers):
        """TXT upload returns 202 and creates a pending document."""
        with patch("app.api.routes.documents.ingest_document") as mock_task:
            mock_task.delay = AsyncMock()
            content = b"Hello world. This is a test document with enough content."
            resp = await client.post(
                "/api/documents/upload",
                files={"file": ("test.txt", io.BytesIO(content), "text/plain")},
                headers=auth_headers,
            )
        assert resp.status_code == 202
        data = resp.json()
        assert data["original_filename"] == "test.txt"
        assert data["status"] == "pending"
        assert data["file_size"] == len(content)

    async def test_upload_unsupported_type(self, client, auth_headers):
        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("image.png", io.BytesIO(b"fake"), "image/png")},
            headers=auth_headers,
        )
        assert resp.status_code == 400

    async def test_upload_requires_auth(self, client):
        resp = await client.post(
            "/api/documents/upload",
            files={"file": ("test.txt", io.BytesIO(b"content"), "text/plain")},
        )
        assert resp.status_code == 403

    async def test_upload_with_custom_title(self, client, auth_headers):
        with patch("app.api.routes.documents.ingest_document") as mock_task:
            mock_task.delay = AsyncMock()
            resp = await client.post(
                "/api/documents/upload",
                files={"file": ("notes.txt", io.BytesIO(b"Some notes here."), "text/plain")},
                data={"title": "My Custom Title"},
                headers=auth_headers,
            )
        assert resp.status_code == 202
        assert resp.json()["title"] == "My Custom Title"


class TestDocumentList:
    async def test_list_empty(self, client, auth_headers):
        resp = await client.get("/api/documents", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["documents"] == []
        assert data["total"] == 0

    async def test_list_after_upload(self, client, auth_headers):
        with patch("app.api.routes.documents.ingest_document") as mock_task:
            mock_task.delay = AsyncMock()
            await client.post(
                "/api/documents/upload",
                files={"file": ("a.txt", io.BytesIO(b"content a"), "text/plain")},
                headers=auth_headers,
            )
            await client.post(
                "/api/documents/upload",
                files={"file": ("b.txt", io.BytesIO(b"content b"), "text/plain")},
                headers=auth_headers,
            )

        resp = await client.get("/api/documents", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 2

    async def test_list_pagination(self, client, auth_headers):
        with patch("app.api.routes.documents.ingest_document") as mock_task:
            mock_task.delay = AsyncMock()
            for i in range(5):
                await client.post(
                    "/api/documents/upload",
                    files={"file": (f"doc{i}.txt", io.BytesIO(b"content"), "text/plain")},
                    headers=auth_headers,
                )

        resp = await client.get("/api/documents?page=1&page_size=2", headers=auth_headers)
        data = resp.json()
        assert data["total"] == 5
        assert len(data["documents"]) == 2
        assert data["page"] == 1

    async def test_list_isolation(self, client):
        """User A cannot see User B's documents."""
        # Create user A
        await client.post("/api/auth/register", json={
            "email": "usera@example.com", "username": "usera", "password": "password123"
        })
        resp_a = await client.post("/api/auth/login", json={
            "email": "usera@example.com", "password": "password123"
        })
        headers_a = {"Authorization": f"Bearer {resp_a.json()['access_token']}"}

        # Create user B
        await client.post("/api/auth/register", json={
            "email": "userb@example.com", "username": "userb", "password": "password123"
        })
        resp_b = await client.post("/api/auth/login", json={
            "email": "userb@example.com", "password": "password123"
        })
        headers_b = {"Authorization": f"Bearer {resp_b.json()['access_token']}"}

        # User A uploads a document
        with patch("app.api.routes.documents.ingest_document") as mock_task:
            mock_task.delay = AsyncMock()
            await client.post(
                "/api/documents/upload",
                files={"file": ("secret.txt", io.BytesIO(b"secret content"), "text/plain")},
                headers=headers_a,
            )

        # User B should see 0 documents
        resp = await client.get("/api/documents", headers=headers_b)
        assert resp.json()["total"] == 0


class TestDocumentDelete:
    async def test_delete_own_document(self, client, auth_headers):
        with patch("app.api.routes.documents.ingest_document") as mock_task:
            mock_task.delay = AsyncMock()
            upload = await client.post(
                "/api/documents/upload",
                files={"file": ("del.txt", io.BytesIO(b"to delete"), "text/plain")},
                headers=auth_headers,
            )
        doc_id = upload.json()["id"]

        with patch("app.services.retrieval.vector_store.VectorStoreService.delete_document_vectors",
                   new_callable=AsyncMock, return_value=0):
            resp = await client.delete(f"/api/documents/{doc_id}", headers=auth_headers)
        assert resp.status_code == 204

        # Confirm it's gone
        get_resp = await client.get(f"/api/documents/{doc_id}", headers=auth_headers)
        assert get_resp.status_code == 404

    async def test_delete_nonexistent(self, client, auth_headers):
        resp = await client.delete("/api/documents/99999", headers=auth_headers)
        assert resp.status_code == 404

    async def test_delete_another_users_doc(self, client):
        """User B cannot delete User A's document."""
        # Register both
        for email, username in [("dua@x.com", "dua"), ("dub@x.com", "dub")]:
            await client.post("/api/auth/register", json={
                "email": email, "username": username, "password": "password123"
            })

        resp_a = await client.post("/api/auth/login", json={"email": "dua@x.com", "password": "password123"})
        resp_b = await client.post("/api/auth/login", json={"email": "dub@x.com", "password": "password123"})
        headers_a = {"Authorization": f"Bearer {resp_a.json()['access_token']}"}
        headers_b = {"Authorization": f"Bearer {resp_b.json()['access_token']}"}

        with patch("app.api.routes.documents.ingest_document") as mock_task:
            mock_task.delay = AsyncMock()
            upload = await client.post(
                "/api/documents/upload",
                files={"file": ("mine.txt", io.BytesIO(b"mine"), "text/plain")},
                headers=headers_a,
            )
        doc_id = upload.json()["id"]

        resp = await client.delete(f"/api/documents/{doc_id}", headers=headers_b)
        assert resp.status_code == 404
