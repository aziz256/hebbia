"""Tests for cell endpoints: run cell, get cell, SSE stream."""
import pytest
import json


# ---------------------------------------------------------------------------
# Get cell
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_get_cell(matrix_with_doc):
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    cell_id = matrix["cells"][0]["id"]

    resp = await ac.get(f"/api/cells/{cell_id}", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == cell_id
    assert data["status"] == "idle"
    assert data["doc_id"] == doc_id
    assert data["value"] is None
    assert isinstance(data["agent_trace"], list)


@pytest.mark.asyncio
async def test_get_cell_not_found(auth_client):
    ac, headers, _ = auth_client
    resp = await ac.get("/api/cells/nonexistent-id", headers=headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_cell_requires_auth(matrix_with_doc):
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    cell_id = matrix["cells"][0]["id"]
    resp = await ac.get(f"/api/cells/{cell_id}")
    assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Run cell (Celery mocked)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_run_cell_dispatches_task(matrix_with_doc, mocker):
    """Running a cell should dispatch a Celery task and mark it running."""
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    cell_id = matrix["cells"][0]["id"]

    mock_task = mocker.patch("app.api.cells.resolve_cell_task")
    mock_task.delay = mocker.MagicMock()

    resp = await ac.post(f"/api/cells/{cell_id}/run", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["cell_id"] == cell_id
    assert data["status"] == "running"

    # Verify Celery delay was called with the cell ID
    mock_task.delay.assert_called_once_with(cell_id)


@pytest.mark.asyncio
async def test_run_cell_marks_running_in_db(matrix_with_doc, mocker):
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    cell_id = matrix["cells"][1]["id"]

    mock_task = mocker.patch("app.api.cells.resolve_cell_task")
    mock_task.delay = mocker.MagicMock()

    await ac.post(f"/api/cells/{cell_id}/run", headers=headers)

    resp = await ac.get(f"/api/cells/{cell_id}", headers=headers)
    assert resp.json()["status"] == "running"


@pytest.mark.asyncio
async def test_run_cell_not_found(auth_client, mocker):
    ac, headers, _ = auth_client
    mocker.patch("app.api.cells.resolve_cell_task")
    resp = await ac.post("/api/cells/nonexistent-id/run", headers=headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_run_cell_requires_auth(matrix_with_doc, mocker):
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    cell_id = matrix["cells"][0]["id"]
    mocker.patch("app.api.cells.resolve_cell_task")
    resp = await ac.post(f"/api/cells/{cell_id}/run")
    assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Cell statuses on the matrix after individual runs
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_run_individual_cells_independent(matrix_with_doc, mocker):
    """Running one cell should not affect the other cell's status."""
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    cell_a = matrix["cells"][0]["id"]
    cell_b = matrix["cells"][1]["id"]

    mock_task = mocker.patch("app.api.cells.resolve_cell_task")
    mock_task.delay = mocker.MagicMock()

    # Only run cell_a
    await ac.post(f"/api/cells/{cell_a}/run", headers=headers)

    resp_a = await ac.get(f"/api/cells/{cell_a}", headers=headers)
    resp_b = await ac.get(f"/api/cells/{cell_b}", headers=headers)

    assert resp_a.json()["status"] == "running"
    assert resp_b.json()["status"] == "idle"


# ---------------------------------------------------------------------------
# SSE stream (mocked Redis)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_stream_cell_requires_auth(matrix_with_doc):
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    cell_id = matrix["cells"][0]["id"]
    resp = await ac.get(f"/api/cells/{cell_id}/stream")
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_stream_cell_returns_sse_content_type(matrix_with_doc, mocker):
    """SSE endpoint should return text/event-stream content type."""
    ac, headers, ws_id, doc_id, matrix, _ = matrix_with_doc
    cell_id = matrix["cells"][0]["id"]

    # Mock Redis pub/sub to yield a single DONE event then stop
    done_event = json.dumps({"type": "DONE", "result": {"value": "test"}, "step_index": 0})

    mock_pubsub = mocker.MagicMock()
    mock_pubsub.get_message.side_effect = [
        {"type": "message", "data": done_event.encode()},
        None,
    ]
    mock_pubsub.subscribe = mocker.MagicMock()
    mock_pubsub.unsubscribe = mocker.MagicMock()
    mock_pubsub.close = mocker.MagicMock()

    mock_redis = mocker.MagicMock()
    mock_redis.pubsub.return_value = mock_pubsub

    mocker.patch("redis.from_url", return_value=mock_redis)

    resp = await ac.get(f"/api/cells/{cell_id}/stream", headers=headers)
    assert "text/event-stream" in resp.headers.get("content-type", "")
