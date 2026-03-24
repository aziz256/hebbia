# Matrix — Frontend

Next.js 14 frontend for the Matrix financial intelligence platform.

## Setup

```bash
# 1. Install dependencies
npm install

# 2. Copy and fill env
cp .env.local.example .env.local

# 3. Run dev server
npm run dev
```

Visit http://localhost:3000

## Architecture

- **Next.js 14 App Router** + TypeScript
- **TanStack Table v8** — virtualized, resizable matrix grid
- **Tailwind CSS** — design system matching the PRD spec (DM Sans, DM Mono, Syne fonts)
- **Radix UI** — accessible headless components
- **SSE** — real-time agent step streaming per cell

## Pages

- `/login` — email/password auth
- `/` — workspace home, list & create workspaces
- `/workspace/[workspaceId]` — matrix grid with document panel

## Key components

- `components/grid/MatrixGrid.tsx` — main TanStack Table grid
- `components/grid/CellComponent.tsx` — cell with all 5 states (idle/running/resolved/not_found/error)
- `components/sidebar/DocumentPanel.tsx` — drag-and-drop document upload
- `components/sidebar/CellInspector.tsx` — citation + agent trace panel
- `components/modals/AddColumnModal.tsx` — question editor with templates
