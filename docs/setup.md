# Setup & Development Guide

## Prerequisites

- Python 3.11+
- Node.js 18+ and npm
- Docker and Docker Compose
- An Anthropic API key

## Environment Configuration

### Backend (`backend/.env`)

Copy the example file and fill in required values:

```bash
cp backend/.env.example backend/.env
```

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/matrix` | PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection string |
| `ANTHROPIC_API_KEY` | *(required)* | Your Anthropic API key |
| `SECRET_KEY` | `dev-secret-key-change-in-production` | JWT signing secret — **change in production** |
| `ALGORITHM` | `HS256` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `10080` (7 days) | JWT token lifetime |
| `STORAGE_BUCKET` | `matrix-documents` | MinIO/S3 bucket name |
| `STORAGE_ENDPOINT` | `http://localhost:9000` | MinIO endpoint URL |
| `STORAGE_ACCESS_KEY` | `minioadmin` | MinIO access key |
| `STORAGE_SECRET_KEY` | `minioadmin` | MinIO secret key |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed CORS origins (JSON array) |
| `AGENT_DEFAULT_BUDGET` | `5` | Default max tool calls per cell |
| `AGENT_MODEL` | `claude-opus-4-6` | Claude model ID to use |

### Frontend (`frontend/.env.local`)

```bash
cp frontend/.env.local.example frontend/.env.local
```

| Variable | Default | Description |
|----------|---------|-------------|
| `NEXT_PUBLIC_BACKEND_URL` | `http://localhost:8000` | Backend API base URL |

## Starting the Application

### Option A: One-command start (recommended)

The `start.sh` script handles everything:

```bash
./start.sh
```

It will:
1. Start Docker services (PostgreSQL, Redis, MinIO)
2. Create a Python virtualenv and install backend deps
3. Install frontend npm dependencies
4. Run database migrations (Alembic)
5. Start FastAPI server on port 8000
6. Start Celery worker (if Redis is available)
7. Start Next.js dev server on port 3000

### Option B: Manual setup

**1. Start Docker infrastructure:**
```bash
cd backend
docker-compose up -d
```

**2. Backend:**
```bash
cd backend
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head            # Run DB migrations
uvicorn app.main:app --reload --port 8000
```

**3. Celery worker (in a separate terminal):**
```bash
cd backend
source venv/bin/activate
celery -A app.workers.celery_app worker --loglevel=info
```

**4. Frontend:**
```bash
cd frontend
npm install
npm run dev
```

## Docker Services

Defined in `backend/docker-compose.yml`:

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| `postgres` | `postgres:15` | 5432 | Primary database |
| `redis` | `redis:7` | 6379 | Task broker + pub/sub |
| `minio` | `minio/minio:latest` | 9000 (API), 9001 (console) | Object storage |

MinIO console credentials: `minioadmin` / `minioadmin`

## Database Migrations

Migrations are managed with Alembic:

```bash
cd backend
source venv/bin/activate

# Apply all pending migrations
alembic upgrade head

# Create a new migration after model changes
alembic revision --autogenerate -m "description"

# Roll back one migration
alembic downgrade -1
```

## Storage Fallback

If MinIO is unreachable, the storage service falls back to local filesystem storage at `backend/local_storage/`. This is automatic and requires no configuration.

## API Documentation

FastAPI auto-generates interactive API docs:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
