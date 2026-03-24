# API Reference

Base URL: `http://localhost:8000`

Interactive docs: `http://localhost:8000/docs` (Swagger UI)

## Authentication

All endpoints except `/api/auth/register`, `/api/auth/login`, and `/health` require a Bearer token:

```
Authorization: Bearer <access_token>
```

Tokens are JWTs, valid for 7 days by default.

---

## Health

### `GET /health`

Liveness check.

**Response:**
```json
{ "status": "ok", "version": "1.0.0" }
```

---

## Auth — `/api/auth`

### `POST /api/auth/register`

Create a new user account.

**Request body:**
```json
{
  "email": "user@example.com",
  "password": "secret123",
  "name": "Jane Smith"
}
```

**Response `200`:**
```json
{
  "id": "uuid",
  "email": "user@example.com",
  "name": "Jane Smith",
  "created_at": "2026-03-24T10:00:00Z"
}
```

**Errors:** `400` if email already registered.

---

### `POST /api/auth/login`

Authenticate and receive a JWT token.

**Request body:**
```json
{
  "email": "user@example.com",
  "password": "secret123"
}
```

**Response `200`:**
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer"
}
```

**Errors:** `401` if credentials invalid.

---

### `GET /api/auth/me`

Get the currently authenticated user.

**Response `200`:** `UserOut` schema (same as register response)

---

## Workspaces — `/api/workspaces`

### `POST /api/workspaces`

Create a new workspace.

**Request body:**
```json
{ "name": "Q4 2025 Earnings" }
```

**Response `200`:**
```json
{
  "id": "uuid",
  "name": "Q4 2025 Earnings",
  "owner_id": "uuid",
  "created_at": "2026-03-24T10:00:00Z"
}
```

---

### `GET /api/workspaces`

List all workspaces owned by the current user.

**Response `200`:** Array of workspace objects.

---

## Documents — `/api/documents`

### `POST /api/documents/upload?workspace_id={id}`

Upload a document file. Accepts PDF, XLSX, DOCX, PPTX, CSV, TXT.

**Request:** `multipart/form-data` with a `file` field.

**Response `200`:**
```json
{
  "id": "uuid",
  "workspace_id": "uuid",
  "filename": "annual-report-2025.pdf",
  "file_type": "pdf",
  "page_count": 42,
  "created_at": "..."
}
```

The backend automatically parses the document (extracts page count, TOC) after upload.

---

### `GET /api/documents/{doc_id}/page/{n}`

Get the text content of page `n` (1-indexed).

**Response `200`:**
```json
{ "page": 5, "text": "Revenue for Q4 2025 was $3.2B..." }
```

---

### `POST /api/documents/{doc_id}/grep`

Search a document for a keyword or phrase.

**Request body:**
```json
{ "query": "net revenue" }
```

**Response `200`:**
```json
{
  "hits": [
    {
      "page": 7,
      "match_count": 3,
      "context": "...Net Revenue increased 12% to $3.2B...",
      "all_contexts": ["...context 1...", "...context 2..."]
    }
  ]
}
```

---

### `GET /api/documents/{doc_id}/toc`

Get the document's table of contents.

**Response `200`:**
```json
{
  "entries": [
    { "title": "Financial Highlights", "page": 3 },
    { "title": "Revenue", "page": 7 }
  ]
}
```

---

### `GET /api/documents/{doc_id}/tables/{page}`

Extract structured tables from a specific page.

**Response `200`:**
```json
{
  "tables": [
    {
      "headers": ["Quarter", "Revenue", "Growth"],
      "rows": [
        ["Q4 2025", "$3.2B", "+12%"],
        ["Q3 2025", "$2.9B", "+8%"]
      ]
    }
  ]
}
```

---

## Matrices — `/api/matrices`

### `POST /api/matrices`

Create a new matrix with documents and questions.

**Request body:**
```json
{
  "workspace_id": "uuid",
  "name": "Revenue Analysis",
  "document_ids": ["doc-uuid-1", "doc-uuid-2"],
  "questions": [
    {
      "label": "Total Revenue",
      "tag": "total_revenue",
      "col_type": "numeric",
      "budget": 5,
      "web_search": false,
      "expected_format": "$X.XB",
      "domain_context": "Look for consolidated revenue figures"
    }
  ]
}
```

**Response `200`:** Full `MatrixOut` object (see below).

---

### `GET /api/matrices/{matrix_id}`

Get a matrix with all its questions, documents, and cells.

**Response `200`:**
```json
{
  "id": "uuid",
  "name": "Revenue Analysis",
  "status": "idle",
  "questions": [
    {
      "id": "uuid",
      "label": "Total Revenue",
      "tag": "total_revenue",
      "col_type": "numeric",
      "col_order": 0,
      "budget": 5
    }
  ],
  "matrix_documents": [
    { "id": "uuid", "doc_id": "uuid", "row_order": 0 }
  ],
  "cells": [
    {
      "id": "uuid",
      "doc_id": "uuid",
      "question_id": "uuid",
      "status": "idle",
      "value": null
    }
  ]
}
```

---

### `POST /api/matrices/{matrix_id}/questions`

Add a new question (column) to an existing matrix.

**Request body:** `QuestionCreate` schema (same as `questions[]` item above).

**Response `200`:** Updated `MatrixOut` object.

---

### `POST /api/matrices/{matrix_id}/run`

Dispatch all `idle` or `error` cells to the Celery task queue.

**Response `200`:**
```json
{ "dispatched": 8 }
```

---

### `POST /api/matrices/{matrix_id}/export/csv`

Export the matrix as a CSV file.

**Response `200`:** `text/csv` streaming response.

Rows = documents, columns = questions, cells = extracted values.

---

## Cells — `/api/cells`

### `POST /api/cells/{cell_id}/run`

Dispatch a single cell to be resolved by the agent.

**Response `200`:**
```json
{ "cell_id": "uuid", "status": "running" }
```

---

### `GET /api/cells/{cell_id}/stream`

Server-Sent Events (SSE) stream of live agent step events.

**Response:** `text/event-stream`

Each event is a JSON payload:

```
data: {"type": "THINK", "text": "I should search for revenue figures..."}

data: {"type": "TOOL_CALL", "tool": "grep", "params": {"query": "total revenue"}, "text": "Searching for 'total revenue'"}

data: {"type": "OBSERVATION", "result_summary": "Found 3 matches on pages 7, 12, 18"}

data: {"type": "SYNTHESIS", "text": "Based on page 7, total revenue was $3.2B"}

data: {"type": "DONE", "value": "$3.2B", "confidence": "HIGH", "page": 7, "excerpt": "Net revenue for Q4 2025 was $3.2 billion...", "highlight": "$3.2 billion"}
```

The stream closes after a `DONE` or `ERROR` event.

**SSE Event Types:**

| Type | Fields |
|------|--------|
| `THINK` | `text` |
| `TOOL_CALL` | `tool`, `params`, `text` |
| `OBSERVATION` | `result_summary` |
| `SYNTHESIS` | `text` |
| `DONE` | `value`, `confidence`, `page`, `excerpt`, `highlight`, `change`, `direction`, `label` |
| `ERROR` | `text` (error message) |

---

### `GET /api/cells/{cell_id}`

Get the current state of a cell.

**Response `200`:** Full `CellOut` object including `agent_trace` array.

---

## Error Responses

All endpoints return standard HTTP error responses:

```json
{ "detail": "Error description" }
```

| Code | Meaning |
|------|---------|
| `400` | Bad request / validation error |
| `401` | Missing or invalid authentication token |
| `403` | Forbidden (resource belongs to another user) |
| `404` | Resource not found |
| `422` | Pydantic validation error (request body invalid) |
| `500` | Internal server error |
