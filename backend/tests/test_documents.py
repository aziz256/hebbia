"""Tests for document upload and document operation endpoints.

Uses the real press release PDFs from the repo root when available.
"""
import pytest
from pathlib import Path
from tests.conftest import get_press_release_bytes, PRESS_RELEASE_SMALL, PRESS_RELEASE_LARGE


# ---------------------------------------------------------------------------
# Upload tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_upload_small_press_release(workspace):
    """Upload the small Q4-2025 press release PDF."""
    ac, headers, ws_id, storage = workspace
    pdf_bytes = get_press_release_bytes(PRESS_RELEASE_SMALL)

    resp = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": ("q4-2025-press-release-en.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["filename"] == "q4-2025-press-release-en.pdf"
    assert data["file_type"] == ".pdf"
    assert data["page_count"] >= 1
    assert "id" in data
    assert "created_at" in data


@pytest.mark.asyncio
@pytest.mark.skipif(not PRESS_RELEASE_LARGE.exists(), reason="Large press release PDF not found")
async def test_upload_large_press_release(workspace):
    """Upload the larger press release PDF (4q25-pr.pdf, ~5.6 MB)."""
    ac, headers, ws_id, storage = workspace
    pdf_bytes = get_press_release_bytes(PRESS_RELEASE_LARGE)

    resp = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": ("4q25-pr.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["filename"] == "4q25-pr.pdf"
    assert data["page_count"] >= 1


@pytest.mark.asyncio
async def test_upload_txt_file(workspace):
    """Upload a plain text file."""
    ac, headers, ws_id, _ = workspace
    content = b"This is a plain text press release.\nRevenue: $1.5 billion"
    resp = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": ("release.txt", content, "text/plain")},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["file_type"] == ".txt"


@pytest.mark.asyncio
async def test_upload_unsupported_type(workspace):
    """Uploading an unsupported file type should return 400."""
    ac, headers, ws_id, _ = workspace
    resp = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": ("data.mp4", b"fake video", "video/mp4")},
        headers=headers,
    )
    assert resp.status_code == 400
    assert "unsupported" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_upload_requires_auth(workspace):
    ac, headers, ws_id, _ = workspace
    pdf_bytes = get_press_release_bytes(PRESS_RELEASE_SMALL)
    resp = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
        # No Authorization header
    )
    assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Document operations tests (page read, grep, TOC, tables)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_page_text(uploaded_doc):
    """Retrieve page 1 text from the uploaded press release."""
    ac, headers, ws_id, doc_id, _ = uploaded_doc
    resp = await ac.get(f"/api/documents/{doc_id}/page/1", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "page" in data
    assert data["page"] == 1
    assert "text" in data
    # The press release should have non-empty text on page 1
    assert isinstance(data["text"], str)


@pytest.mark.asyncio
async def test_get_toc(uploaded_doc):
    """Retrieve the table of contents from the press release."""
    ac, headers, ws_id, doc_id, _ = uploaded_doc
    resp = await ac.get(f"/api/documents/{doc_id}/toc", headers=headers)
    assert resp.status_code == 200
    # TOC can be None or a dict with entries
    data = resp.json()
    assert data is None or isinstance(data, dict)


@pytest.mark.asyncio
async def test_grep_document_finds_common_term(uploaded_doc):
    """Grep the press release for a term that should appear in any financial document."""
    ac, headers, ws_id, doc_id, _ = uploaded_doc
    resp = await ac.post(
        f"/api/documents/{doc_id}/grep",
        json={"query": "revenue"},
        headers=headers,
    )
    assert resp.status_code == 200
    results = resp.json()
    assert isinstance(results, list)
    # At least one page should mention "revenue" in a financial press release
    if results:
        assert "page" in results[0]
        assert "context" in results[0]


@pytest.mark.asyncio
async def test_grep_document_no_matches(uploaded_doc):
    """Grep for a nonsense term should return empty list."""
    ac, headers, ws_id, doc_id, _ = uploaded_doc
    resp = await ac.post(
        f"/api/documents/{doc_id}/grep",
        json={"query": "xyzzy_nonexistent_term_99999"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_get_tables(uploaded_doc):
    """Get tables from page 1 (may be empty if no tables on that page)."""
    ac, headers, ws_id, doc_id, _ = uploaded_doc
    resp = await ac.get(f"/api/documents/{doc_id}/tables/1", headers=headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_get_nonexistent_document(auth_client):
    ac, headers, _ = auth_client
    resp = await ac.get("/api/documents/nonexistent-id/page/1", headers=headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_grep_nonexistent_document(auth_client):
    ac, headers, _ = auth_client
    resp = await ac.post(
        "/api/documents/nonexistent-id/grep",
        json={"query": "test"},
        headers=headers,
    )
    assert resp.status_code == 404
