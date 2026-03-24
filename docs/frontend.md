# Frontend

The frontend is a Next.js 14 application using React 18, TypeScript, and Tailwind CSS.

## Pages

### Login (`frontend/app/login/page.tsx`)

Handles both login and registration via a toggle. On success, stores JWT in `localStorage` under the key `matrix_token` and redirects to `/`.

**State:** `mode: "login" | "register"`, `email`, `password`, `name`, `loading`, `error`

**Flow:**
- Login → `api.auth.login()` → store token → redirect
- Register → `api.auth.register()` → auto-login → store token → redirect

---

### Home (`frontend/app/page.tsx`)

Workspace listing page. Fetches all workspaces on mount and allows creating new ones.

**State:** `workspaces: Workspace[]`, `newName: string`, `loading`

**Actions:**
- Click workspace card → navigate to `/workspace/[id]`
- "New Workspace" form → `api.workspaces.create()` → append to list

---

### Workspace (`frontend/app/workspace/[workspaceId]/page.tsx`)

Main application page. Three-panel layout:

```
┌──────────────┬────────────────────────────────┬──────────────┐
│  Document    │       Matrix Grid              │    Cell      │
│  Panel       │   (TanStack Table)             │  Inspector   │
│  (sidebar)   │                                │  (sidebar)   │
└──────────────┴────────────────────────────────┴──────────────┘
```

**State:**
- `matrix: Matrix | null` — Current matrix data
- `documents: Document[]` — All workspace documents
- `selectedCell: Cell | null` — Cell open in inspector
- `isAddColumnModalOpen: boolean`

**Polling:** Fetches matrix every 2 seconds while any cell has `status === "running"`.

---

## Components

### MatrixGrid (`frontend/components/grid/MatrixGrid.tsx`)

The central data table. Uses **TanStack Table v8** for:
- Virtualized rendering (handles large matrices)
- Resizable columns
- Custom cell rendering

**Structure:**
- Rows: documents (ordered by `matrix_documents[].row_order`)
- Columns: questions (ordered by `questions[].col_order`) + a "Document" header column
- Cells: `CellComponent` instances

**Column definition:**
```typescript
const columns = [
  // "Document" column — shows filename
  { id: "document", header: "Document", cell: ({ row }) => row.original.filename },
  // One column per Question
  ...matrix.questions.map(q => ({
    id: q.id,
    header: q.label,
    cell: ({ row }) => {
      const cell = findCell(row.original.doc_id, q.id)
      return <CellComponent cell={cell} onRun={handleRun} onSelect={handleSelect} />
    }
  }))
]
```

**"Add Column" button** in the header bar opens `AddColumnModal`.

**"Run All" button** calls `api.matrices.run(matrix.id)` and begins polling.

---

### CellComponent (`frontend/components/grid/CellComponent.tsx`)

Renders a single cell in one of five visual states:

| Status | Appearance | Interaction |
|--------|-----------|-------------|
| `idle` | `—` placeholder | Click → run cell |
| `running` | Shimmer animation + "Processing..." | None |
| `resolved` | Value + change indicator + page citation | Click → open inspector |
| `not_found` | Amber background + "Not found" | Click → open inspector |
| `error` | Red background + error snippet | Click → open inspector |

**Change indicators:**
- `direction: "up"` → `▲` in green + change percentage
- `direction: "down"` → `▼` in red + change percentage
- `direction: "neutral"` → `●` in gray

**Confidence badge:** LOW / MEDIUM / HIGH shown as color-coded dot.

---

### DocumentPanel (`frontend/components/sidebar/DocumentPanel.tsx`)

Left sidebar for managing documents in the workspace.

**Features:**
- Drag-and-drop file upload using `react-dropzone`
- Accepted formats: PDF, XLSX, DOCX, PPTX, CSV, TXT
- Shows list of uploaded documents with filename and page count
- Upload calls `api.documents.upload(file, workspaceId)`
- New documents are automatically included when creating a matrix

---

### CellInspector (`frontend/components/sidebar/CellInspector.tsx`)

Right sidebar that shows details for the selected cell.

**Sections:**
1. **Value** — Extracted answer with confidence badge
2. **Citation** — Page number, excerpt, highlighted phrase
3. **Agent Trace** — Chronological list of all agent steps

**Agent Trace rendering:**

| Step Type | Icon | Content |
|-----------|------|---------|
| `THINK` | 🧠 | Agent's reasoning text |
| `TOOL_CALL` | 🔧 | Tool name + parameters |
| `OBSERVATION` | 👁 | Tool result summary |
| `SYNTHESIS` | ✍️ | Final reasoning before answer |
| `DONE` | ✅ | Final answer |

**Live updates:** Subscribes to SSE via `lib/sse.ts` while cell status is `running`. Appends steps in real-time. Unsubscribes on DONE/ERROR.

---

### AddColumnModal (`frontend/components/modals/AddColumnModal.tsx`)

Modal dialog for configuring a new question column.

**Fields:**

| Field | Input | Description |
|-------|-------|-------------|
| Label | Text | Column header shown in the grid |
| Tag | Text | Short identifier/slug |
| Type | Select | `text`, `numeric`, `percent`, `date`, `boolean` |
| Budget | Number | Max tool calls (1–20, default: 5) |
| Web Search | Toggle | Allow agent to search the web (future feature) |
| Expected Format | Text | Format hint, e.g. `$X.XB`, `YYYY-MM-DD` |
| Domain Context | Textarea | Extra instructions for the agent |

**Submit:** If no matrix exists → `api.matrices.create()` with selected documents. If matrix exists → `api.matrices.addQuestion()`.

---

## Client Libraries (`frontend/lib/`)

### API Client (`api.ts`)

Typed wrapper around `fetch()`:

```typescript
const api = {
  auth: {
    login(credentials): Promise<Token>,
    register(data): Promise<UserOut>,
    me(): Promise<UserOut>,
  },
  workspaces: {
    list(): Promise<Workspace[]>,
    create(data): Promise<Workspace>,
  },
  documents: {
    upload(file: File, workspaceId: string): Promise<Document>,
  },
  matrices: {
    create(data): Promise<Matrix>,
    get(id): Promise<Matrix>,
    addQuestion(matrixId, question): Promise<Matrix>,
    run(id): Promise<{ dispatched: number }>,
    exportCsv(id): Promise<Blob>,
  },
  cells: {
    run(id): Promise<{ cell_id: string, status: string }>,
    get(id): Promise<Cell>,
  },
}
```

All requests automatically inject `Authorization: Bearer {token}` from `localStorage`.

---

### SSE Client (`sse.ts`)

```typescript
function subscribeToCell(
  cellId: string,
  onEvent: (event: SSEEvent) => void,
  onDone: (event: SSEEvent) => void,
  onError: (error: Error) => void,
): () => void  // Returns unsubscribe function
```

Implementation:
```typescript
const source = new EventSource(`${BACKEND_URL}/api/cells/${cellId}/stream`, {
  headers: { Authorization: `Bearer ${token}` },
})
source.onmessage = (e) => {
  const event = JSON.parse(e.data) as SSEEvent
  if (event.type === "DONE") { onDone(event); source.close() }
  else if (event.type === "ERROR") { onError(...); source.close() }
  else { onEvent(event) }
}
return () => source.close()
```

---

### Types (`types.ts`)

All TypeScript interfaces mirror the backend Pydantic schemas. See [data-models.md](./data-models.md#typescript-interfaces-frontendlibtypests) for full definitions.

---

## Styling

**Framework:** Tailwind CSS 3.4 with custom design tokens in `tailwind.config.ts`.

**Fonts** (loaded via `next/font`):
- `DM Sans` — Body text
- `DM Mono` — Code/monospace
- `Syne` — Headings

**Color palette:**

| Token | Usage |
|-------|-------|
| `background` | Page background |
| `surface` | Card/panel backgrounds |
| `text-primary` | Main text |
| `text-secondary` | Muted labels |
| `text-tertiary` | Placeholder text |
| `accent` | Interactive elements, focus rings |
| `positive` | Positive change (green) |
| `negative` | Negative change (red) |
| `neutral` | Neutral/unchanged (gray) |

**Cell state colors:**
- Resolved: default surface
- Running: pulsing shimmer animation
- Not found: amber/yellow tint
- Error: red tint

---

## State Management

The app uses React's built-in `useState` and `useEffect` — no external state library.

Data fetching uses:
- `SWR` for some data-fetching hooks
- Direct `useEffect` + `api.*` calls for most data
- Polling every 2 seconds for running cells (stopped when no cells are running)
- EventSource (SSE) for live agent step streaming

Token persistence: `localStorage` key `matrix_token`. On page load, if no token is found, user is redirected to `/login`.
