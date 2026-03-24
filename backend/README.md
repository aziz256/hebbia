# Matrix — Backend

FastAPI backend for the Matrix financial intelligence platform.

## Setup

```bash
# 1. Start infrastructure
docker-compose up -d

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy and fill env
cp .env.example .env

# 4. Run API server
uvicorn app.main:app --reload --port 8000

# 5. Run Celery worker (separate terminal)
celery -A app.workers.celery_app worker --loglevel=info
```

## API docs
Visit http://localhost:8000/docs

## Architecture

- **FastAPI** — async REST API with auto-generated OpenAPI spec
- **PostgreSQL** (via SQLAlchemy async) — workspaces, documents, matrices, cells
- **Celery + Redis** — parallel cell job dispatch
- **MinIO** (S3-compatible) — document file storage
- **Anthropic Claude** — agent LLM with tool use
- **pdfplumber + PyMuPDF** — layout-aware PDF parsing
- **SSE** — real-time agent step streaming to frontend
