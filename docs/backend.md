# Backend

The backend is a Python FastAPI application with async SQLAlchemy, Celery workers, and Redis.

## Entry Point (`backend/app/main.py`)

```python
app = FastAPI(title="Matrix API", version="1.0.0")
```

On startup (lifespan context manager):
- Creates all SQLAlchemy tables (`Base.metadata.create_all`)
- Initializes async DB engine

CORS is configured to allow requests from `settings.cors_origins` (default: `http://localhost:3000`).

Routers registered at:
- `/api/auth` — Authentication
- `/api/workspaces` — Workspace management
- `/api/documents` — Document upload and search
- `/api/matrices` — Matrix and question management
- `/api/cells` — Cell execution and SSE streaming

---

## Configuration (`backend/app/config.py`)

Uses Pydantic `BaseSettings` to load from environment variables and `.env` file:

```python
class Settings(BaseSettings):
    database_url: str
    redis_url: str
    anthropic_api_key: str
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080
    storage_bucket: str = "matrix-documents"
    storage_endpoint: str = "http://localhost:9000"
    storage_access_key: str = "minioadmin"
    storage_secret_key: str = "minioadmin"
    cors_origins: list[str] = ["http://localhost:3000"]
    agent_default_budget: int = 5
    agent_model: str = "claude-opus-4-6"

    class Config:
        env_file = ".env"
```

Accessed anywhere via `from app.config import settings`.

---

## Database (`backend/app/database.py`)

Async SQLAlchemy setup:

```python
engine = create_async_engine(settings.database_url, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()
```

FastAPI dependency for getting a DB session:

```python
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
```

All routes use `db: AsyncSession = Depends(get_db)`.

---

## Authentication (`backend/app/auth.py`)

### Password Handling

Uses `passlib` with bcrypt:

```python
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(plain: str) -> str: ...
def verify_password(plain: str, hashed: str) -> bool: ...
```

### JWT Tokens

```python
def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    # Encodes {"sub": email, "exp": now + expires_delta}
    return jose.jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
```

### Auth Dependency

```python
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    # Decodes JWT, looks up user by email, returns User ORM object
```

Used in all protected routes: `current_user: User = Depends(get_current_user)`.

---

## Document Parser (`backend/app/services/document_parser.py`)

Wraps two PDF libraries for robust extraction:

- **pdfplumber** — Layout-aware text and table extraction
- **PyMuPDF (fitz)** — Fast page count and metadata

```python
class DocumentParser:
    def __init__(self, file_bytes: bytes, filename: str): ...

    def get_page_count(self) -> int: ...
    def get_page_text(self, page_num: int) -> dict: ...        # {"text": str, "tables": list}
    def get_page_range(self, start: int, end: int) -> list: ... # list of page dicts
    def grep(self, query: str) -> list[Hit]: ...
    def get_toc(self) -> TableOfContents: ...
    def get_tables(self, page: int) -> list[Table]: ...
```

### `grep` Implementation

Scans every page for the query string (case-insensitive). For each match:
- Records page number and match count
- Extracts ±200 character context window around the match

### Table Normalization

Tables extracted by pdfplumber are normalized to:
```python
{
    "headers": ["Column A", "Column B"],
    "rows": [["val1", "val2"], ...]
}
```

Empty or single-row tables are filtered out.

---

## Storage Service (`backend/app/services/storage.py`)

Abstracts over two storage backends:

```python
class StorageService:
    def _s3_available(self) -> bool: ...       # Check MinIO connectivity
    def upload_file(self, content: bytes, doc_id: str, filename: str) -> str: ...
    def download_file(self, storage_url: str) -> bytes: ...
```

**Logic:**
1. On `upload_file`: try S3 first; if unavailable, write to `local_storage/{doc_id}/{filename}`
2. On `download_file`: detect storage type from URL prefix; read from S3 or local FS
3. S3 availability is checked by attempting a `head_bucket` call on startup

**MinIO bucket creation:** Automatically creates the bucket if it doesn't exist.

---

## API Routers

### Auth (`backend/app/api/auth.py`)

| Endpoint | Handler |
|----------|---------|
| `POST /api/auth/register` | Hash password, create User, return UserOut |
| `POST /api/auth/login` | Verify password, create JWT, return Token |
| `GET /api/auth/me` | Return current user from JWT |

### Workspaces (`backend/app/api/workspaces.py`)

| Endpoint | Handler |
|----------|---------|
| `POST /api/workspaces` | Create Workspace owned by current user |
| `GET /api/workspaces` | List Workspaces where `owner_id == current_user.id` |

### Documents (`backend/app/api/documents.py`)

| Endpoint | Handler |
|----------|---------|
| `POST /api/documents/upload` | Save file to storage, parse metadata (page count, TOC), create Document record |
| `GET /api/documents/{id}/page/{n}` | Return page text via DocumentParser |
| `POST /api/documents/{id}/grep` | Return grep hits |
| `GET /api/documents/{id}/toc` | Return TOC |
| `GET /api/documents/{id}/tables/{page}` | Return tables |

Document upload flow:
1. Read multipart file bytes
2. Upload to StorageService → get `storage_url`
3. Parse with DocumentParser → get `page_count`, `toc`
4. Create and save Document ORM record

### Matrices (`backend/app/api/matrices.py`)

| Endpoint | Handler |
|----------|---------|
| `POST /api/matrices` | Create Matrix, Questions, MatrixDocuments, and empty Cells (one per doc×question) |
| `GET /api/matrices/{id}` | Fetch full Matrix with related objects |
| `POST /api/matrices/{id}/questions` | Add Question, create new Cells for it |
| `POST /api/matrices/{id}/run` | Dispatch all idle/error Cells via Celery |
| `POST /api/matrices/{id}/export/csv` | Stream CSV of matrix values |

### Cells (`backend/app/api/cells.py`)

| Endpoint | Handler |
|----------|---------|
| `POST /api/cells/{id}/run` | Set cell status=running, dispatch `resolve_cell_task` |
| `GET /api/cells/{id}/stream` | SSE: subscribe to Redis `cell:{id}`, yield events |
| `GET /api/cells/{id}` | Return full CellOut |

SSE endpoint implementation:
```python
async def stream_cell(cell_id: str):
    pubsub = redis.pubsub()
    await pubsub.subscribe(f"cell:{cell_id}")
    async def generate():
        async for message in pubsub.listen():
            if message["type"] == "message":
                data = json.loads(message["data"])
                yield f"data: {json.dumps(data)}\n\n"
                if data["type"] in ("DONE", "ERROR"):
                    break
    return StreamingResponse(generate(), media_type="text/event-stream")
```

---

## Celery Workers (`backend/app/workers/`)

### Configuration (`celery_app.py`)

```python
celery_app = Celery(
    "matrix",
    broker=settings.redis_url,
    backend=settings.redis_url,
)
celery_app.conf.update(
    task_serializer="json",
    worker_prefetch_multiplier=1,  # one task at a time
    task_acks_late=True,           # ack after completion (safer)
)
```

### `resolve_cell_task` (`tasks.py`)

The main background job:

```python
@celery_app.task(bind=True, max_retries=3)
def resolve_cell_task(self, cell_id: str):
    # 1. Fetch Cell + Document + Question from DB
    # 2. Download document bytes from storage
    # 3. Run async agent loop (asyncio.run(run_agent(...)))
    # 4. For each event:
    #    a. Publish to Redis pub/sub "cell:{cell_id}"
    #    b. Save AgentStep to DB
    # 5. On DONE: update Cell with result fields
    # 6. On ERROR: update Cell with error status
```

The task retries up to 3 times on failure with exponential backoff.

---

## Database Migrations

Alembic is configured in `backend/alembic.ini` and `backend/alembic/env.py`.

```bash
# Apply all migrations
alembic upgrade head

# Create migration after model changes
alembic revision --autogenerate -m "add export_jobs table"

# Show migration history
alembic history
```
