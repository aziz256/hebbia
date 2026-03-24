"""
End-to-end workflow tests using the real press release PDFs.

These tests simulate the complete user journey:
  1. Register & login
  2. Create a workspace
  3. Upload both press releases
  4. Create a matrix with financial analysis questions
  5. Add an additional question column
  6. Run the matrix (Celery mocked)
  7. Inspect individual cells
  8. Export CSV and verify structure

No Anthropic API or Redis/Celery worker is required — those are mocked.
"""
import pytest
import csv
import io
from tests.conftest import get_press_release_bytes, PRESS_RELEASE_SMALL, PRESS_RELEASE_LARGE


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

FINANCIAL_QUESTIONS = [
    {"label": "What is the company name?", "col_type": "text", "budget": 3},
    {"label": "What quarter does this press release cover?", "col_type": "text", "budget": 3},
    {"label": "What is the total revenue?", "col_type": "numeric", "budget": 5,
     "expected_format": "USD billions, e.g. $1.23B"},
    {"label": "What is the net income?", "col_type": "numeric", "budget": 5,
     "expected_format": "USD millions"},
    {"label": "What is the EPS (earnings per share)?", "col_type": "numeric", "budget": 5},
]


# ---------------------------------------------------------------------------
# Complete single-document workflow
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_full_workflow_single_press_release(workspace, mocker):
    """
    Full journey: upload Q4 press release → create matrix → run → export CSV.
    """
    ac, headers, ws_id, storage = workspace
    mock_task = mocker.patch("app.api.matrices.resolve_cell_task")
    mock_task.delay = mocker.MagicMock()
    mocker.patch("app.api.cells.resolve_cell_task", mock_task)

    # Step 1: Upload press release
    pdf_bytes = get_press_release_bytes(PRESS_RELEASE_SMALL)
    upload_resp = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": ("q4-2025-press-release-en.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert upload_resp.status_code == 200
    doc = upload_resp.json()
    doc_id = doc["id"]
    assert doc["page_count"] >= 1

    # Step 2: Create matrix with questions
    matrix_resp = await ac.post("/api/matrices", json={
        "workspace_id": ws_id,
        "name": "Q4 2025 Press Release Analysis",
        "doc_ids": [doc_id],
        "questions": FINANCIAL_QUESTIONS,
    }, headers=headers)
    assert matrix_resp.status_code == 200
    matrix = matrix_resp.json()
    matrix_id = matrix["id"]

    assert matrix["name"] == "Q4 2025 Press Release Analysis"
    assert len(matrix["questions"]) == len(FINANCIAL_QUESTIONS)
    assert len(matrix["matrix_documents"]) == 1
    # 1 doc × 5 questions = 5 cells
    assert len(matrix["cells"]) == len(FINANCIAL_QUESTIONS)
    assert all(c["status"] == "idle" for c in matrix["cells"])

    # Step 3: Add an extra question column
    add_q_resp = await ac.post(f"/api/matrices/{matrix_id}/questions", json={
        "label": "What is the dividend per share?",
        "col_type": "numeric",
        "budget": 3,
    }, headers=headers)
    assert add_q_resp.status_code == 200
    updated = add_q_resp.json()
    assert len(updated["questions"]) == len(FINANCIAL_QUESTIONS) + 1
    assert len(updated["cells"]) == len(FINANCIAL_QUESTIONS) + 1

    # Step 4: Run the full matrix
    run_resp = await ac.post(f"/api/matrices/{matrix_id}/run", headers=headers)
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert run_data["dispatched"] == len(FINANCIAL_QUESTIONS) + 1  # all idle cells

    # Step 5: Verify all cells are now running
    matrix_resp2 = await ac.get(f"/api/matrices/{matrix_id}", headers=headers)
    cells = matrix_resp2.json()["cells"]
    assert all(c["status"] == "running" for c in cells)

    # Step 6: Inspect individual cells
    for cell in cells[:2]:
        cell_resp = await ac.get(f"/api/cells/{cell['id']}", headers=headers)
        assert cell_resp.status_code == 200
        cell_data = cell_resp.json()
        assert cell_data["doc_id"] == doc_id

    # Step 7: Export CSV
    csv_resp = await ac.post(f"/api/matrices/{matrix_id}/export/csv", headers=headers)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]

    reader = csv.reader(io.StringIO(csv_resp.content.decode("utf-8")))
    rows = list(reader)
    assert len(rows) >= 2  # header + data row
    header = rows[0]
    assert header[0] == "Document"
    assert "What is the company name?" in header
    assert "What is the total revenue?" in header
    assert rows[1][0] == "q4-2025-press-release-en.pdf"


# ---------------------------------------------------------------------------
# Two press releases workflow
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_full_workflow_two_press_releases(workspace, mocker):
    """
    Upload both press releases, create a comparison matrix, and export.
    """
    ac, headers, ws_id, storage = workspace
    mock_task = mocker.patch("app.api.matrices.resolve_cell_task")
    mock_task.delay = mocker.MagicMock()

    # Upload first press release
    small_bytes = get_press_release_bytes(PRESS_RELEASE_SMALL)
    resp1 = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": ("q4-2025-press-release-en.pdf", small_bytes, "application/pdf")},
        headers=headers,
    )
    assert resp1.status_code == 200
    doc1_id = resp1.json()["id"]

    # Upload second press release (use large if exists, else use small again with different name)
    if PRESS_RELEASE_LARGE.exists():
        large_bytes = PRESS_RELEASE_LARGE.read_bytes()
        filename2 = "4q25-pr.pdf"
    else:
        large_bytes = small_bytes
        filename2 = "q4-2025-press-release-copy.pdf"

    resp2 = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": (filename2, large_bytes, "application/pdf")},
        headers=headers,
    )
    assert resp2.status_code == 200
    doc2_id = resp2.json()["id"]

    assert doc1_id != doc2_id

    # Create matrix with both documents
    matrix_resp = await ac.post("/api/matrices", json={
        "workspace_id": ws_id,
        "name": "Cross-Quarter Comparison",
        "doc_ids": [doc1_id, doc2_id],
        "questions": [
            {"label": "What is the total revenue?", "col_type": "numeric", "budget": 5},
            {"label": "What quarter is covered?", "col_type": "text", "budget": 3},
        ],
    }, headers=headers)
    assert matrix_resp.status_code == 200
    matrix = matrix_resp.json()
    matrix_id = matrix["id"]

    # 2 docs × 2 questions = 4 cells
    assert len(matrix["cells"]) == 4
    assert len(matrix["matrix_documents"]) == 2

    doc_ids_in_matrix = {md["doc_id"] for md in matrix["matrix_documents"]}
    assert doc1_id in doc_ids_in_matrix
    assert doc2_id in doc_ids_in_matrix

    # Run all cells
    run_resp = await ac.post(f"/api/matrices/{matrix_id}/run", headers=headers)
    assert run_resp.json()["dispatched"] == 4

    # Export CSV — should have 2 data rows (one per document)
    csv_resp = await ac.post(f"/api/matrices/{matrix_id}/export/csv", headers=headers)
    reader = csv.reader(io.StringIO(csv_resp.content.decode("utf-8")))
    rows = list(reader)
    assert len(rows) == 3  # header + 2 docs


# ---------------------------------------------------------------------------
# Document operations workflow
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_document_analysis_operations(workspace):
    """
    Upload press release then exercise all document analysis endpoints:
    grep, goto, toc, tables.
    """
    ac, headers, ws_id, storage = workspace
    pdf_bytes = get_press_release_bytes(PRESS_RELEASE_SMALL)

    upload = await ac.post(
        f"/api/documents/upload?workspace_id={ws_id}",
        files={"file": ("q4-2025-press-release-en.pdf", pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert upload.status_code == 200
    doc = upload.json()
    doc_id = doc["id"]
    page_count = doc["page_count"]

    # Grep for financial terms
    for term in ["revenue", "earnings", "quarter"]:
        grep_resp = await ac.post(
            f"/api/documents/{doc_id}/grep",
            json={"query": term},
            headers=headers,
        )
        assert grep_resp.status_code == 200
        assert isinstance(grep_resp.json(), list)

    # Grep with no results
    grep_empty = await ac.post(
        f"/api/documents/{doc_id}/grep",
        json={"query": "zzz_nonexistent_zzz"},
        headers=headers,
    )
    assert grep_empty.status_code == 200
    assert grep_empty.json() == []

    # Read page 1
    page_resp = await ac.get(f"/api/documents/{doc_id}/page/1", headers=headers)
    assert page_resp.status_code == 200
    page_data = page_resp.json()
    assert page_data["page"] == 1
    assert "text" in page_data

    # Get TOC
    toc_resp = await ac.get(f"/api/documents/{doc_id}/toc", headers=headers)
    assert toc_resp.status_code == 200

    # Get tables from page 1
    tables_resp = await ac.get(f"/api/documents/{doc_id}/tables/1", headers=headers)
    assert tables_resp.status_code == 200
    assert isinstance(tables_resp.json(), list)

    # Read last page if multi-page
    if page_count > 1:
        last_resp = await ac.get(f"/api/documents/{doc_id}/page/{page_count}", headers=headers)
        assert last_resp.status_code == 200


# ---------------------------------------------------------------------------
# Re-run workflow (error → re-run)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_rerun_matrix_skips_running_cells(matrix_with_doc, mocker):
    """
    After running the matrix, running it again should not re-dispatch already-running cells.
    """
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    matrix_id = matrix["id"]

    mock_task = mocker.patch("app.api.matrices.resolve_cell_task")
    mock_task.delay = mocker.MagicMock()

    # First run — dispatches 2 idle cells
    run1 = await ac.post(f"/api/matrices/{matrix_id}/run", headers=headers)
    assert run1.json()["dispatched"] == 2

    # Second run — all cells are now "running", so 0 dispatched
    run2 = await ac.post(f"/api/matrices/{matrix_id}/run", headers=headers)
    assert run2.json()["dispatched"] == 0


# ---------------------------------------------------------------------------
# Auth boundary tests in full workflow context
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_unauthenticated_cannot_access_matrix(matrix_with_doc):
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    matrix_id = matrix["id"]

    # All endpoints should reject unauthenticated requests (403 = no header, 401 = bad token)
    for resp in [
        await ac.get(f"/api/matrices/{matrix_id}"),
        await ac.post(f"/api/matrices/{matrix_id}/run"),
        await ac.post(f"/api/matrices/{matrix_id}/export/csv"),
    ]:
        assert resp.status_code in (401, 403)

    cell_id = matrix["cells"][0]["id"]
    for resp in [
        await ac.get(f"/api/cells/{cell_id}"),
        await ac.post(f"/api/cells/{cell_id}/run"),
    ]:
        assert resp.status_code in (401, 403)
