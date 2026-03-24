# Matrix — Documentation

Matrix is an AI-powered financial document analysis platform. It uses Claude agents to extract structured financial information from documents (PDFs, Excel, Word, etc.) and presents results in an interactive spreadsheet-like matrix interface.

## Documentation Index

| File | Description |
|------|-------------|
| [setup.md](./setup.md) | Local development setup and environment configuration |
| [architecture.md](./architecture.md) | System architecture, infrastructure, and component overview |
| [data-models.md](./data-models.md) | Database schema, ORM models, and Pydantic schemas |
| [api.md](./api.md) | REST API reference (all endpoints, request/response shapes) |
| [agent.md](./agent.md) | Agentic loop, tools, prompts, and reasoning pipeline |
| [backend.md](./backend.md) | Backend services: auth, storage, document parsing, workers |
| [frontend.md](./frontend.md) | Frontend pages, components, and client-server communication |
| [workflows.md](./workflows.md) | End-to-end user workflows and data flows |

## Quick Start

```bash
# Clone and enter project
cd /path/to/Hebbia

# Set your Anthropic API key
echo "ANTHROPIC_API_KEY=sk-..." >> backend/.env

# Start everything (Docker services + backend + frontend)
./start.sh
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API docs (Swagger): http://localhost:8000/docs
- MinIO console: http://localhost:9001

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14, React 18, TypeScript, Tailwind CSS, TanStack Table |
| Backend | Python 3.11, FastAPI (async), SQLAlchemy 2.0 |
| AI | Anthropic Claude (`claude-opus-4-6`) via tool use API |
| Task Queue | Celery 5 + Redis |
| Database | PostgreSQL (async via asyncpg) |
| Object Storage | MinIO (S3-compatible) with local filesystem fallback |
| Streaming | Server-Sent Events (SSE) via Redis pub/sub |
