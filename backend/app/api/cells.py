import json
import asyncio

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.matrix import Cell
from app.models.user import User
from app.schemas import CellOut
from app.auth import get_current_user
from app.config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/cells", tags=["cells"])


@router.post("/{cell_id}/run")
async def run_cell(
    cell_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Cell).where(Cell.id == cell_id))
    cell = result.scalar_one_or_none()
    if not cell:
        raise HTTPException(status_code=404, detail="Cell not found")

    from app.workers.tasks import resolve_cell_task
    resolve_cell_task.delay(cell_id)
    cell.status = "running"
    await db.commit()
    return {"cell_id": cell_id, "status": "running"}


@router.get("/{cell_id}/stream")
async def stream_cell(
    cell_id: str,
    current_user: User = Depends(get_current_user),
):
    """SSE endpoint — subscribes to Redis pub/sub for this cell's events."""
    import redis

    async def event_generator():
        r = redis.from_url(settings.redis_url)
        pubsub = r.pubsub()
        pubsub.subscribe(f"cell:{cell_id}")
        try:
            for _ in range(300):  # max 5 minutes at 1s intervals
                message = pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message["type"] == "message":
                    data = message["data"]
                    if isinstance(data, bytes):
                        data = data.decode()
                    yield f"data: {data}\n\n"
                    event = json.loads(data)
                    if event.get("type") in ("DONE", "ERROR"):
                        break
                await asyncio.sleep(0.5)
        finally:
            pubsub.unsubscribe(f"cell:{cell_id}")
            pubsub.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{cell_id}", response_model=CellOut)
async def get_cell(
    cell_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Cell).where(Cell.id == cell_id))
    cell = result.scalar_one_or_none()
    if not cell:
        raise HTTPException(status_code=404, detail="Cell not found")
    return cell
