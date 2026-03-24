#!/bin/bash
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

log()  { echo -e "${GREEN}[matrix]${NC} $1"; }
warn() { echo -e "${YELLOW}[warn]${NC}   $1"; }
error(){ echo -e "${RED}[error]${NC}  $1"; exit 1; }

# ── Cleanup on Ctrl-C ────────────────────────────────────────────────────────
PIDS=()
cleanup() {
  echo ""
  log "Shutting down..."
  for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done
  wait 2>/dev/null
  log "Done."
}
trap cleanup EXIT INT TERM

# ── Infrastructure (optional Docker) ─────────────────────────────────────────
if docker info > /dev/null 2>&1; then
  log "Starting infrastructure (Postgres, Redis, MinIO)..."
  cd "$BACKEND" && docker compose up -d
  log "Waiting for Postgres..."
  for i in $(seq 1 20); do
    docker compose exec -T postgres pg_isready -U postgres -q 2>/dev/null && break
    sleep 1
  done
else
  warn "Docker not running — using SQLite + local file storage (no Redis/MinIO needed)."
  warn "Celery worker will be skipped. Cells will run synchronously instead."
  # Switch to SQLite if .env still points to postgres
  if grep -q "postgresql" "$BACKEND/.env" 2>/dev/null; then
    sed -i.bak 's|DATABASE_URL=.*|DATABASE_URL=sqlite+aiosqlite:///./matrix.db|' "$BACKEND/.env"
    sed -i.bak 's|CORS_ORIGINS=http://localhost:3000|CORS_ORIGINS=["http://localhost:3000"]|' "$BACKEND/.env" 2>/dev/null || true
    log "Switched DATABASE_URL to SQLite in .env"
  fi
fi

# ── .env setup ───────────────────────────────────────────────────────────────
if [ ! -f "$BACKEND/.env" ]; then
  warn ".env not found — creating from example..."
  cp "$BACKEND/.env.example" "$BACKEND/.env"
  # Use SQLite by default for zero-config startup
  sed -i.bak 's|DATABASE_URL=.*|DATABASE_URL=sqlite+aiosqlite:///./matrix.db|' "$BACKEND/.env"
  sed -i.bak 's|CORS_ORIGINS=.*|CORS_ORIGINS=["http://localhost:3000"]|' "$BACKEND/.env"
  warn "Edit $BACKEND/.env and add your ANTHROPIC_API_KEY to enable the agent."
fi

# ── Python venv ───────────────────────────────────────────────────────────────
if [ ! -d "$BACKEND/.venv" ]; then
  log "Creating Python virtualenv..."
  if command -v uv &>/dev/null; then
    uv venv "$BACKEND/.venv" --python 3.11
  else
    python3 -m venv "$BACKEND/.venv"
  fi
fi

log "Installing backend dependencies..."
if command -v uv &>/dev/null; then
  cd "$BACKEND" && uv pip install -q -r requirements.txt
else
  "$BACKEND/.venv/bin/pip" install -q -r "$BACKEND/requirements.txt"
fi

# ── Frontend deps ─────────────────────────────────────────────────────────────
if [ ! -f "$FRONTEND/.env.local" ]; then
  cp "$FRONTEND/.env.local.example" "$FRONTEND/.env.local"
fi

if [ ! -d "$FRONTEND/node_modules" ]; then
  log "Installing frontend dependencies..."
  cd "$FRONTEND" && npm install --silent
fi

# ── Start services ────────────────────────────────────────────────────────────
log "Starting FastAPI on http://localhost:8000 ..."
cd "$BACKEND"
"$BACKEND/.venv/bin/uvicorn" app.main:app --reload --port 8000 --log-level warning &
PIDS+=($!)

# Only start Celery if Redis is reachable
if command -v redis-cli &>/dev/null && redis-cli ping &>/dev/null; then
  log "Starting Celery worker..."
  cd "$BACKEND"
  "$BACKEND/.venv/bin/celery" -A app.workers.celery_app worker --loglevel=warning &
  PIDS+=($!)
else
  warn "Redis not reachable — Celery worker skipped (agent cells won't run asynchronously)."
fi

log "Starting Next.js on http://localhost:3000 ..."
cd "$FRONTEND"
npm run dev &
PIDS+=($!)

# Wait for API to be ready
log "Waiting for API..."
for i in $(seq 1 15); do
  curl -s http://localhost:8000/health > /dev/null 2>&1 && break
  sleep 1
done

echo ""
echo -e "  ${GREEN}✓${NC} Frontend   → http://localhost:3000"
echo -e "  ${GREEN}✓${NC} API        → http://localhost:8000"
echo -e "  ${GREEN}✓${NC} API docs   → http://localhost:8000/docs"
echo ""
log "Press Ctrl+C to stop all services."

wait -n 2>/dev/null || wait
