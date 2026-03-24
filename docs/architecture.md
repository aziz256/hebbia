# System Architecture

## High-Level Overview

```
┌─────────────────────────────────────────────────────────┐
│                      User Browser                        │
│              Next.js 14 (port 3000)                     │
│   Pages: /, /login, /workspace/[id]                     │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTP / SSE
                       ▼
┌─────────────────────────────────────────────────────────┐
│               FastAPI Backend (port 8000)                │
│  Routers: /api/auth, /workspaces, /documents,           │
│           /matrices, /cells                             │
│  Async SQLAlchemy ORM + JWT auth                        │
└────┬───────────────────────────────────────┬────────────┘
     │ Dispatches tasks                       │ Reads/writes
     ▼                                        ▼
┌──────────────┐                    ┌──────────────────────┐
│ Celery Worker│                    │    PostgreSQL DB      │
│  (Redis     │                    │  Users, Workspaces,   │
│   broker)   │                    │  Documents, Matrices, │
│             │                    │  Cells, AgentSteps    │
│  Agent Loop │                    └──────────────────────┘
│  (Claude)   │
└──────┬───────┘
       │ Publishes events         ┌──────────────────────┐
       ▼                          │     MinIO / S3        │
┌──────────────┐                  │  (Document Storage)   │
│    Redis     │◄─────────────────│                       │
│  (pub/sub)  │  Worker downloads └──────────────────────┘
└──────┬───────┘  documents
       │ SSE stream
       ▼
┌─────────────────────────────────────────────────────────┐
│           FastAPI SSE Endpoint (/api/cells/{id}/stream) │
│           Bridges Redis pub/sub → HTTP EventSource      │
└─────────────────────────────────────────────────────────┘
```

## Repository Structure

```
Hebbia/
├── backend/                    # Python FastAPI application
│   ├── app/
│   │   ├── main.py             # App factory, CORS, router registration
│   │   ├── config.py           # Pydantic Settings (env vars)
│   │   ├── database.py         # Async SQLAlchemy engine & session factory
│   │   ├── auth.py             # JWT creation/validation, password hashing
│   │   ├── schemas.py          # All Pydantic request/response schemas
│   │   ├── agent/
│   │   │   ├── loop.py         # Core agentic loop (run_agent)
│   │   │   ├── tools.py        # AgentTools class (grep, goto, etc.)
│   │   │   └── prompts.py      # System & user prompt builders
│   │   ├── api/
│   │   │   ├── auth.py         # /api/auth routes
│   │   │   ├── workspaces.py   # /api/workspaces routes
│   │   │   ├── documents.py    # /api/documents routes
│   │   │   ├── matrices.py     # /api/matrices routes
│   │   │   └── cells.py        # /api/cells routes + SSE endpoint
│   │   ├── models/
│   │   │   ├── user.py         # User ORM model
│   │   │   ├── workspace.py    # Workspace ORM model
│   │   │   ├── document.py     # Document ORM model
│   │   │   └── matrix.py       # Matrix, Question, Cell, AgentStep models
│   │   ├── services/
│   │   │   ├── document_parser.py  # PDF/Office text + table extraction
│   │   │   └── storage.py          # S3/MinIO + local filesystem abstraction
│   │   └── workers/
│   │       ├── celery_app.py   # Celery app configuration
│   │       └── tasks.py        # resolve_cell_task (main background job)
│   ├── requirements.txt
│   ├── docker-compose.yml
│   └── local_storage/          # Fallback storage directory
│
├── frontend/                   # Next.js 14 TypeScript application
│   ├── app/
│   │   ├── layout.tsx          # Root layout (fonts, metadata)
│   │   ├── page.tsx            # Home: workspace list
│   │   ├── globals.css         # Global styles + Tailwind base
│   │   ├── login/page.tsx      # Login / register
│   │   └── workspace/[workspaceId]/page.tsx  # Matrix workspace
│   ├── components/
│   │   ├── grid/
│   │   │   ├── MatrixGrid.tsx      # TanStack Table grid
│   │   │   └── CellComponent.tsx   # Cell renderer (all states)
│   │   ├── sidebar/
│   │   │   ├── DocumentPanel.tsx   # File upload sidebar
│   │   │   └── CellInspector.tsx   # Agent trace inspector
│   │   └── modals/
│   │       └── AddColumnModal.tsx  # Add question column
│   └── lib/
│       ├── api.ts              # Typed API client
│       ├── types.ts            # TypeScript interfaces
│       ├── sse.ts              # SSE subscription helper
│       └── utils.ts            # Utility functions
│
├── start.sh                    # Full-stack orchestration script
├── matrix-prd.docx             # Product requirements document
└── docs/                       # This documentation
```

## Component Responsibilities

### FastAPI Backend (`backend/app/main.py`)

- Bootstraps the async SQLAlchemy engine on startup
- Registers all API routers under `/api`
- Configures CORS for the frontend origin
- Exposes a `/health` liveness endpoint

### Agent System (`backend/app/agent/`)

The core intelligence layer. See [agent.md](./agent.md) for full details.

- `loop.py` — Orchestrates Claude with tool use; streams step events via Redis
- `tools.py` — Implements document tools (grep, goto, get_toc, get_tables, get_page_range)
- `prompts.py` — Builds structured prompts with financial analyst instructions

### Background Workers (`backend/app/workers/`)

- `celery_app.py` — Celery configured with Redis broker; single-task-at-a-time processing
- `tasks.py` — `resolve_cell_task`: fetches cell/doc/question from DB, downloads file, runs agent, writes results

### Document Parser (`backend/app/services/document_parser.py`)

Wraps `pdfplumber` and `pymupdf` (fitz) to extract:
- Page text with layout preservation
- Structured tables (headers + rows)
- Table of contents
- Keyword search across all pages

### Storage Service (`backend/app/services/storage.py`)

Abstraction layer over MinIO (S3-compatible) with automatic fallback to local filesystem when MinIO is unreachable.

### SSE Streaming (`backend/app/api/cells.py`)

The `/api/cells/{id}/stream` endpoint:
1. Subscribes to Redis pub/sub channel `cell:{cell_id}`
2. Yields each message as an SSE event
3. Closes when a `DONE` or `ERROR` event is received

### Frontend (`frontend/`)

See [frontend.md](./frontend.md) for full details.

- `MatrixGrid` — TanStack Table with documents as rows, questions as columns
- `CellComponent` — State-aware cell renderer with click-to-run and click-to-inspect
- `CellInspector` — Live agent trace display via SSE
- `DocumentPanel` — Drag-and-drop document upload

## Data Flow: Cell Resolution

```
User clicks cell
      │
      ▼
api.cells.run(cell_id)  →  POST /api/cells/{id}/run
      │
      ▼
FastAPI dispatches Celery task: resolve_cell_task.delay(cell_id)
      │
      ▼
Celery worker picks up task
  1. Fetch Cell, Document, Question from PostgreSQL
  2. Download document bytes from MinIO/local storage
  3. Initialize DocumentParser with bytes
  4. Call run_agent(question, parser, budget)
      │
      ├── Agent emits THINK event  ──────────────────────┐
      ├── Agent calls tool (grep/goto/...)               │
      ├── Tool executes, returns result                  │ Redis pub/sub
      ├── Agent emits TOOL_CALL + OBSERVATION events ────┤ channel:
      ├── (repeat up to budget times)                   │ "cell:{id}"
      └── Agent emits SYNTHESIS + DONE event ────────────┘
      │
      ▼
Worker writes AgentSteps to PostgreSQL
Worker updates Cell with value, confidence, page, excerpt, etc.
      │
      ▼                          ▼
                       SSE endpoint reads Redis,
                       streams events to browser
                              │
                              ▼
                    CellInspector renders live steps
                    MatrixGrid polls and updates cell value
```

## Concurrency Model

- **FastAPI**: Fully async (async/await throughout), runs on uvicorn with asyncio event loop
- **Celery**: Synchronous workers with `prefetch_multiplier=1` (one task at a time per worker); wraps async `run_agent` with `asyncio.run()`
- **Database**: Async SQLAlchemy with asyncpg driver; session per request
- **Storage**: boto3 (synchronous) called from Celery workers (acceptable since they're sync)
- **Frontend**: React with SWR for polling + EventSource for SSE streaming
