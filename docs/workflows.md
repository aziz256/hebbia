# User Workflows

## Workflow 1: Registration and Login

```
User visits /login
  │
  ├── [Register mode]
  │     Fill name, email, password
  │     → POST /api/auth/register
  │     → On success, auto-login
  │     → POST /api/auth/login
  │     → Store JWT in localStorage["matrix_token"]
  │     → Redirect to /
  │
  └── [Login mode]
        Fill email, password
        → POST /api/auth/login
        → Store JWT in localStorage["matrix_token"]
        → Redirect to /
```

---

## Workflow 2: Create a Workspace

```
User on / (home page)
  │
  Sees list of existing workspaces (GET /api/workspaces)
  │
  Fills "New workspace" name + clicks Create
  → POST /api/workspaces { name: "Q4 2025 Analysis" }
  → Workspace appears in list
  │
  Clicks workspace card
  → Navigate to /workspace/[workspaceId]
```

---

## Workflow 3: Upload Documents

```
User on /workspace/[id]
  │
  In Document Panel (left sidebar):
  │
  Drag-and-drop file OR click to browse
  → POST /api/documents/upload?workspace_id={id} (multipart)
  │
  Backend:
    1. Saves file to MinIO/local storage → storage_url
    2. Parses document → extracts page_count, TOC
    3. Creates Document record in DB
    4. Returns DocumentOut
  │
  Document appears in the panel list
```

---

## Workflow 4: Create a Matrix

```
User on /workspace/[id] with documents uploaded
  │
  Clicks "Add Column" button → AddColumnModal opens
  │
  Fills question fields:
    Label: "Total Revenue"
    Type: numeric
    Budget: 5
    Expected format: "$X.XB"
    Domain context: "Look for consolidated revenue in the income statement"
  │
  Clicks "Add"
  │
  IF no matrix exists:
    → POST /api/matrices {
        workspace_id, name,
        document_ids: [all uploaded doc IDs],
        questions: [{ label, tag, col_type, budget, ... }]
      }
    → Matrix created with empty Cells for all doc×question pairs
  │
  IF matrix already exists:
    → POST /api/matrices/{id}/questions { label, tag, ... }
    → New column added; new Cells created for all docs × new question
  │
  Matrix grid renders with new column
  All cells show "—" (idle status)
```

---

## Workflow 5: Run a Single Cell

```
User clicks an idle cell in the grid
  │
  → POST /api/cells/{cell_id}/run
  → Cell status → "running"
  → Celery task dispatched: resolve_cell_task(cell_id)
  │
  Frontend:
    Starts SSE subscription: GET /api/cells/{cell_id}/stream
    CellInspector opens (right sidebar)
  │
  Backend (Celery worker):
    1. Fetch Cell + Document + Question from PostgreSQL
    2. Download document bytes from MinIO/local storage
    3. Initialize DocumentParser(doc_bytes)
    4. Run agentic loop: run_agent(question, parser, budget)
    │
    Agent loop:
      a. get_toc() → understand document structure
      b. grep("total revenue") → find relevant pages
      c. goto(7) → read full page 7
      d. get_tables(7) → extract income statement table
      e. Synthesize → find "$3.2B" on page 7
    │
    For each agent step:
      → Publish event to Redis "cell:{cell_id}" (pub/sub)
      → Save AgentStep to DB
    │
    On DONE:
      → Update Cell: status="resolved", value="$3.2B",
          confidence="HIGH", page=7, excerpt="...", highlight="$3.2 billion"
  │
  SSE endpoint relays events from Redis → browser
  │
  CellInspector shows live steps:
    [🧠 THINK] I should look at the income statement...
    [🔧 TOOL_CALL] grep("total revenue")
    [👁 OBSERVATION] Found 3 matches on pages 7, 12
    [🔧 TOOL_CALL] get_tables(7)
    [👁 OBSERVATION] Table: Revenue Q4 2025: $3.2B
    [✍️ SYNTHESIS] Total revenue for Q4 2025 is $3.2B
    [✅ DONE] $3.2B (HIGH confidence, page 7)
  │
  Matrix grid cell updates to show "$3.2B" with citation
```

---

## Workflow 6: Run All Cells

```
User clicks "Run All" button
  │
  → POST /api/matrices/{id}/run
  → Backend dispatches Celery task for each idle/error cell
  → Returns { dispatched: N }
  │
  Frontend starts polling GET /api/matrices/{id} every 2 seconds
  │
  Cells progressively update from idle → running → resolved/not_found/error
  │
  User can click any running or completed cell to inspect it
  │
  Polling stops when no cells have status "running"
```

---

## Workflow 7: Inspect Agent Trace

```
User clicks a resolved/not_found/error cell
  │
  CellInspector opens (right sidebar)
  │
  Shows:
    ┌─────────────────────────────────┐
    │ Total Revenue                   │
    │ $3.2B          HIGH confidence  │
    │ Page 7                          │
    │ "Net revenue for Q4 2025 was    │
    │  $3.2 billion..."               │
    │                                 │
    │ Agent Trace                     │
    │ ─────────────────────────────   │
    │ 🧠 I should search for revenue  │
    │ 🔧 grep("total revenue")        │
    │ 👁 3 matches: pages 7, 12, 18   │
    │ 🔧 get_tables(7)                │
    │ 👁 Income statement table found │
    │ ✍️ Revenue is $3.2B on page 7   │
    │ ✅ $3.2B                        │
    └─────────────────────────────────┘
```

---

## Workflow 8: Export to CSV

```
User clicks "Export CSV"
  │
  → POST /api/matrices/{id}/export/csv
  │
  Backend generates CSV:
    Rows: one per document
    Columns: one per question
    Cells: extracted values (or empty if not_found/error)
  │
  Browser downloads file: matrix-{name}.csv
```

---

## Data Flow Summary

```
Upload     Parse     Create      Run        Stream    Update
File    →  Doc    →  Matrix   →  Cell    →  Events →  Grid
  │          │          │          │           │         │
MinIO    Pdfplumber  PostgreSQL  Celery     Redis    Frontend
storage  + PyMuPDF   ORM model   worker    pub/sub    state
```
