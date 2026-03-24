import asyncio
import json
import uuid
from datetime import datetime, timezone

from app.workers.celery_app import celery_app


@celery_app.task(bind=True, name="resolve_cell")
def resolve_cell_task(self, cell_id: str):
    """Celery task: run the agent for a single cell and persist the result."""
    asyncio.run(_resolve_cell_async(cell_id))


async def _resolve_cell_async(cell_id: str):
    import redis as redis_lib
    from sqlalchemy import select

    from app.config import get_settings
    from app.database import AsyncSessionLocal
    from app.models.document import Document
    from app.models.matrix import AgentStep, Cell, Question
    from app.services.storage import download_file
    from app.agent.loop import run_agent

    settings = get_settings()
    r = redis_lib.from_url(settings.redis_url)

    async with AsyncSessionLocal() as db:
        cell_result = await db.execute(select(Cell).where(Cell.id == cell_id))
        cell = cell_result.scalar_one_or_none()
        if not cell:
            return

        doc_result = await db.execute(select(Document).where(Document.id == cell.doc_id))
        doc = doc_result.scalar_one_or_none()

        q_result = await db.execute(select(Question).where(Question.id == cell.question_id))
        question = q_result.scalar_one_or_none()

        if not doc or not question:
            cell.status = "error"
            cell.error_message = "Document or question not found"
            await db.commit()
            return

        cell.status = "running"
        await db.commit()

        channel = f"cell:{cell_id}"

        try:
            doc_content = download_file(doc.storage_url)
            steps = []
            final_result = None

            async for event in run_agent(
                doc_content=doc_content,
                doc_filename=doc.filename,
                doc_id=doc.id,
                question=question.label,
                budget=question.budget,
                expected_format=question.expected_format,
                domain_context=question.domain_context,
            ):
                event["cell_id"] = cell_id
                event["timestamp"] = datetime.now(timezone.utc).isoformat()
                r.publish(channel, json.dumps(event))

                if event["type"] == "DONE":
                    final_result = event.get("result", {})
                else:
                    steps.append(event)

            if final_result:
                if final_result.get("status") == "NOT_FOUND":
                    cell.status = "not_found"
                    cell.error_message = final_result.get("reason", "Answer not found in document")
                else:
                    cell.status = "resolved"
                    cell.value = final_result.get("value")
                    cell.label = final_result.get("label")
                    cell.page = final_result.get("page")
                    cell.excerpt = final_result.get("excerpt")
                    cell.highlight = final_result.get("highlight")
                    cell.confidence = final_result.get("confidence", "MEDIUM")
                    cell.change = final_result.get("change")
                    cell.direction = final_result.get("direction")
                    cell.resolved_at = datetime.now(timezone.utc)

            cell.agent_trace = steps

            for i, step in enumerate(steps):
                db.add(AgentStep(
                    id=str(uuid.uuid4()),
                    cell_id=cell_id,
                    step_index=i,
                    step_type=step["type"],
                    text=step.get("text", ""),
                    tool=step.get("tool"),
                    params=step.get("params"),
                    result_summary=step.get("result_summary"),
                ))

            await db.commit()

        except Exception as e:
            cell.status = "error"
            cell.error_message = str(e)
            await db.commit()
            r.publish(channel, json.dumps({
                "type": "ERROR",
                "text": str(e),
                "cell_id": cell_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }))
