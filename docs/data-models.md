# Data Models

## Entity Relationship Overview

```
User
 └── Workspace (many)
       ├── Document (many)
       └── Matrix (many)
             ├── Question (many)          ← columns
             ├── MatrixDocument (many)    ← rows (ordered doc references)
             └── Cell (many)             ← [document × question] intersections
                   └── AgentStep (many)  ← trace of agent reasoning
```

---

## ORM Models

### User (`backend/app/models/user.py`)

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key, auto-generated |
| `email` | String | Unique, indexed |
| `hashed_password` | String | bcrypt hash |
| `name` | String | Display name (nullable) |
| `created_at` | DateTime | Server-default UTC now |

Relationships:
- `workspaces` → list of `Workspace` (lazy loaded)

---

### Workspace (`backend/app/models/workspace.py`)

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `name` | String | Workspace display name |
| `owner_id` | UUID (FK) | References `users.id` |
| `settings` | JSON | Arbitrary workspace settings |
| `created_at` | DateTime | |

Relationships:
- `owner` → `User`
- `documents` → list of `Document`
- `matrices` → list of `Matrix`

---

### Document (`backend/app/models/document.py`)

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `workspace_id` | UUID (FK) | References `workspaces.id` |
| `filename` | String | Original uploaded filename |
| `storage_url` | String | Path in MinIO or local FS |
| `page_count` | Integer | Total pages (nullable until parsed) |
| `file_type` | String | e.g. `pdf`, `xlsx`, `docx` |
| `toc` | JSON | Table of contents entries |
| `parsed_at` | DateTime | When document was parsed |
| `created_at` | DateTime | |

Supported file types: PDF, XLSX, DOCX, PPTX, CSV, TXT

---

### Matrix (`backend/app/models/matrix.py`)

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `workspace_id` | UUID (FK) | References `workspaces.id` |
| `name` | String | Matrix display name |
| `status` | String | `idle` or `running` |
| `run_at` | DateTime | Last time matrix was run |
| `created_at` | DateTime | |

Relationships:
- `questions` → ordered list of `Question`
- `matrix_documents` → ordered list of `MatrixDocument`
- `cells` → list of `Cell`

---

### Question (`backend/app/models/matrix.py`)

Represents a column in the matrix — a single question to answer per document.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `matrix_id` | UUID (FK) | References `matrices.id` |
| `label` | String | Human-readable column header |
| `tag` | String | Short identifier/slug |
| `col_type` | String | `text`, `numeric`, `percent`, `date`, `boolean` |
| `col_order` | Integer | Column sort order |
| `budget` | Integer | Max tool calls agent may make (default: 5) |
| `web_search` | Boolean | Whether to allow web search (default: false) |
| `domain_context` | String | Extra domain knowledge for the agent |
| `expected_format` | String | Format hint (e.g. `"$X.XB"`, `"YYYY-MM-DD"`) |
| `is_followup` | Boolean | Whether this is a follow-up to another question |

---

### MatrixDocument (`backend/app/models/matrix.py`)

Join table associating documents to a matrix with ordering.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `matrix_id` | UUID (FK) | References `matrices.id` |
| `doc_id` | UUID (FK) | References `documents.id` |
| `row_order` | Integer | Row sort order |

---

### Cell (`backend/app/models/matrix.py`)

Represents the intersection of one document (row) and one question (column).

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `matrix_id` | UUID (FK) | |
| `doc_id` | UUID (FK) | Which document |
| `question_id` | UUID (FK) | Which question |
| `status` | String | See status values below |
| `value` | String | Extracted answer (nullable) |
| `change` | Float | Numeric change vs prior period (nullable) |
| `direction` | String | `up`, `down`, or `neutral` |
| `label` | String | Short label/title for the value |
| `page` | Integer | Source page number |
| `excerpt` | Text | Full quoted passage from document |
| `highlight` | String | Key phrase to highlight |
| `confidence` | String | `LOW`, `MEDIUM`, or `HIGH` |
| `error_message` | Text | Error details if status=error |
| `agent_trace` | JSON | Full array of agent step records |
| `resolved_at` | DateTime | When agent finished |

**Cell Status Values:**

| Status | Meaning |
|--------|---------|
| `idle` | Not yet run |
| `running` | Agent is currently processing |
| `resolved` | Answer found successfully |
| `not_found` | Agent exhausted budget without finding an answer |
| `error` | An error occurred during processing |
| `flagged` | Manually flagged for review (UI only) |

---

### AgentStep (`backend/app/models/matrix.py`)

One step in the agent's reasoning trace for a cell.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `cell_id` | UUID (FK) | References `cells.id` |
| `step_index` | Integer | Sequential step number |
| `step_type` | String | See step types below |
| `text` | Text | Human-readable description of the step |
| `tool` | String | Tool name if step_type=TOOL_CALL (nullable) |
| `params` | JSON | Tool call parameters (nullable) |
| `result_summary` | Text | Summarized tool result (nullable) |
| `timestamp` | DateTime | When step occurred |

**Step Types:**

| Type | Meaning |
|------|---------|
| `THINK` | Agent's internal reasoning / chain of thought |
| `TOOL_CALL` | Agent called a document tool |
| `OBSERVATION` | Result returned from a tool call |
| `SYNTHESIS` | Agent forming its final answer |
| `DONE` | Final answer produced |

---

### ExportJob (`backend/app/models/matrix.py`)

Tracks async export jobs.

| Column | Type | Notes |
|--------|------|-------|
| `id` | UUID | Primary key |
| `matrix_id` | UUID (FK) | |
| `format` | String | Export format (e.g. `csv`, `xlsx`) |
| `status` | String | `pending`, `completed`, or `failed` |
| `download_url` | String | URL to download completed export |
| `created_at` | DateTime | |
| `completed_at` | DateTime | |

---

## Pydantic Schemas (`backend/app/schemas.py`)

Used for API request validation and response serialization.

### Auth

| Schema | Direction | Fields |
|--------|-----------|--------|
| `UserRegister` | Request | `email`, `password`, `name` |
| `UserLogin` | Request | `email`, `password` |
| `UserOut` | Response | `id`, `email`, `name`, `created_at` |
| `Token` | Response | `access_token`, `token_type` |

### Workspace

| Schema | Direction | Fields |
|--------|-----------|--------|
| `WorkspaceCreate` | Request | `name` |
| `WorkspaceOut` | Response | `id`, `name`, `owner_id`, `created_at` |

### Document

| Schema | Direction | Fields |
|--------|-----------|--------|
| `DocumentOut` | Response | `id`, `workspace_id`, `filename`, `file_type`, `page_count`, `created_at` |

### Matrix

| Schema | Direction | Fields |
|--------|-----------|--------|
| `MatrixCreate` | Request | `workspace_id`, `name`, `document_ids[]`, `questions[]` |
| `QuestionCreate` | Request | `label`, `tag`, `col_type`, `budget`, `web_search`, `domain_context`, `expected_format` |
| `MatrixOut` | Response | `id`, `name`, `status`, `questions[]`, `cells[]`, `matrix_documents[]` |
| `CellOut` | Response | `id`, `status`, `value`, `change`, `direction`, `label`, `page`, `excerpt`, `highlight`, `confidence`, `agent_trace[]` |

---

## TypeScript Interfaces (`frontend/lib/types.ts`)

Mirror of the backend schemas used in the Next.js frontend:

```typescript
interface User { id: string; email: string; name?: string; created_at: string }
interface Workspace { id: string; name: string; owner_id: string; created_at: string }
interface Document { id: string; workspace_id: string; filename: string; file_type: string; page_count?: number }
interface Question { id: string; label: string; tag: string; col_type: string; col_order: number; budget: number }
interface Cell {
  id: string
  doc_id: string
  question_id: string
  status: "idle" | "running" | "resolved" | "not_found" | "error" | "flagged"
  value?: string
  change?: number
  direction?: "up" | "down" | "neutral"
  label?: string
  page?: number
  excerpt?: string
  highlight?: string
  confidence?: "LOW" | "MEDIUM" | "HIGH"
  agent_trace?: AgentStep[]
}
interface SSEEvent {
  type: "THINK" | "TOOL_CALL" | "OBSERVATION" | "SYNTHESIS" | "DONE" | "ERROR"
  text?: string
  tool?: string
  params?: Record<string, unknown>
  result_summary?: string
  value?: string
  confidence?: string
  page?: number
  excerpt?: string
}
```
