"""
Shared pytest fixtures for Matrix API tests.

Uses an in-memory SQLite database so no external services are required.
Celery tasks are mocked so no Redis/worker is needed.
Storage is mocked so no MinIO/S3 is needed.
"""
import os
import pytest
import pytest_asyncio
from pathlib import Path
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from unittest.mock import patch, MagicMock

# ---------------------------------------------------------------------------
# Force test environment before any app imports
# ---------------------------------------------------------------------------
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test.db")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-used")
os.environ.setdefault("SECRET_KEY", "test-secret-key")

# ---------------------------------------------------------------------------
# Press release files (at repo root)
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).parent.parent.parent
PRESS_RELEASE_SMALL = REPO_ROOT / "q4-2025-press-release-en.pdf"
PRESS_RELEASE_LARGE = REPO_ROOT / "4q25-pr.pdf"


def get_press_release_bytes(path: Path) -> bytes:
    """Read a press release PDF into bytes, or return a minimal PDF stub if missing."""
    if path.exists():
        return path.read_bytes()
    # Minimal valid PDF so tests can still run without the file
    return b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R>>endobj\nxref\n0 4\n0000000000 65535 f\n0000000009 00000 n\n0000000058 00000 n\n0000000115 00000 n\ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n190\n%%EOF"


# ---------------------------------------------------------------------------
# Async SQLite engine (in-process, no server needed)
# ---------------------------------------------------------------------------
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_matrix.db"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def create_tables():
    """Create all tables once for the test session."""
    # Patch the engine before importing models
    with patch("app.database.engine", test_engine):
        from app.database import Base
        # Import all models so they are registered
        import app.models.user  # noqa
        import app.models.workspace  # noqa
        import app.models.document  # noqa
        import app.models.matrix  # noqa
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()
    # Clean up DB file
    if Path("test_matrix.db").exists():
        Path("test_matrix.db").unlink()


async def override_get_db():
    async with TestSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


@pytest_asyncio.fixture
async def client():
    """HTTP test client with DB and storage overrides."""
    from app.main import app
    from app.database import get_db
    from app.config import get_settings

    app.dependency_overrides[get_db] = override_get_db

    # Patch storage so no MinIO/S3 calls happen
    _storage: dict[str, bytes] = {}

    def mock_upload(content: bytes, doc_id: str, filename: str) -> str:
        url = f"local://{doc_id}/{filename}"
        _storage[url] = content
        return url

    def mock_download(url: str) -> bytes:
        return _storage.get(url, b"")

    with patch("app.api.documents.upload_file", side_effect=mock_upload), \
         patch("app.api.documents.download_file", side_effect=mock_download), \
         patch("app.services.storage.upload_file", side_effect=mock_upload), \
         patch("app.services.storage.download_file", side_effect=mock_download):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            yield ac, _storage

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------
import uuid as _uuid


@pytest_asyncio.fixture
async def auth_client(client):
    """Client with a registered + logged-in user. Returns (client, token, user_data)."""
    ac, storage = client
    email = f"test_{_uuid.uuid4().hex[:8]}@example.com"
    user_data = {"email": email, "password": "password123", "name": "Test User"}

    reg = await ac.post("/api/auth/register", json=user_data)
    assert reg.status_code == 200, reg.text

    login = await ac.post("/api/auth/login", json={"email": email, "password": "password123"})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    headers = {"Authorization": f"Bearer {token}"}
    yield ac, headers, storage


@pytest_asyncio.fixture
async def workspace(auth_client):
    """Creates a workspace and yields (client, headers, workspace_id, storage)."""
    ac, headers, storage = auth_client
    resp = await ac.post("/api/workspaces", json={"name": "Test Workspace"}, headers=headers)
    assert resp.status_code == 200, resp.text
    ws_id = resp.json()["id"]
    yield ac, headers, ws_id, storage


@pytest_asyncio.fixture
async def uploaded_doc(workspace):
    """Uploads the small press release PDF and yields (client, headers, ws_id, doc_id, storage)."""
    ac, headers, ws_id, storage = workspace
    pdf_bytes = get_press_release_bytes(PRESS_RELEASE_SMALL)
    filename = "q4-2025-press-release-en.pdf"
    resp = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": (filename, pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    doc_id = resp.json()["id"]
    yield ac, headers, ws_id, doc_id, storage


@pytest_asyncio.fixture
async def matrix_with_doc(uploaded_doc):
    """Creates a matrix with one document and two questions."""
    ac, headers, ws_id, doc_id, storage = uploaded_doc
    payload = {
        "workspace_id": ws_id,
        "name": "Press Release Analysis",
        "doc_ids": [doc_id],
        "questions": [
            {"label": "What is the company name?", "col_type": "text", "budget": 3},
            {"label": "What is the total revenue?", "col_type": "numeric", "budget": 3},
        ],
    }
    resp = await ac.post("/api/matrices", json=payload, headers=headers)
    assert resp.status_code == 200, resp.text
    matrix = resp.json()
    yield ac, headers, ws_id, doc_id, matrix, storage
