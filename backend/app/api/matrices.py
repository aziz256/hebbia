import csv
import io
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.document import Document
from app.models.matrix import Cell, Matrix, MatrixDocument, Question
from app.models.user import User
from app.schemas import MatrixCreate, MatrixOut, QuestionCreate
from app.auth import get_current_user

router = APIRouter(prefix="/api/matrices", tags=["matrices"])


@router.post("", response_model=MatrixOut)
async def create_matrix(
    data: MatrixCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    matrix_id = str(uuid.uuid4())
    matrix = Matrix(id=matrix_id, workspace_id=data.workspace_id, name=data.name)
    db.add(matrix)

    for i, doc_id in enumerate(data.doc_ids):
        db.add(MatrixDocument(
            id=str(uuid.uuid4()),
            matrix_id=matrix_id,
            doc_id=doc_id,
            row_order=i,
        ))

    for i, q in enumerate(data.questions):
        question_id = str(uuid.uuid4())
        db.add(Question(
            id=question_id,
            matrix_id=matrix_id,
            label=q.label,
            tag=q.tag,
            col_type=q.col_type,
            col_order=i,
            budget=q.budget,
            web_search=q.web_search,
            domain_context=q.domain_context,
            expected_format=q.expected_format,
            is_followup=q.is_followup,
        ))
        for doc_id in data.doc_ids:
            db.add(Cell(
                id=str(uuid.uuid4()),
                matrix_id=matrix_id,
                doc_id=doc_id,
                question_id=question_id,
                status="idle",
            ))

    await db.commit()
    db.expire_all()
    result = await db.execute(
        select(Matrix)
        .where(Matrix.id == matrix_id)
        .options(
            selectinload(Matrix.questions),
            selectinload(Matrix.matrix_documents),
            selectinload(Matrix.cells),
        )
    )
    return result.scalar_one()


@router.get("/{matrix_id}", response_model=MatrixOut)
async def get_matrix(
    matrix_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Matrix)
        .where(Matrix.id == matrix_id)
        .options(
            selectinload(Matrix.questions),
            selectinload(Matrix.matrix_documents),
            selectinload(Matrix.cells),
        )
    )
    matrix = result.scalar_one_or_none()
    if not matrix:
        raise HTTPException(status_code=404, detail="Matrix not found")
    return matrix


@router.post("/{matrix_id}/questions", response_model=MatrixOut)
async def add_question(
    matrix_id: str,
    q: QuestionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a new question column to an existing matrix and create its cells."""
    result = await db.execute(
        select(Matrix)
        .where(Matrix.id == matrix_id)
        .options(
            selectinload(Matrix.questions),
            selectinload(Matrix.matrix_documents),
            selectinload(Matrix.cells),
        )
    )
    matrix = result.scalar_one_or_none()
    if not matrix:
        raise HTTPException(status_code=404, detail="Matrix not found")

    col_order = len(matrix.questions)
    question_id = str(uuid.uuid4())
    db.add(Question(
        id=question_id,
        matrix_id=matrix_id,
        label=q.label,
        tag=q.tag,
        col_type=q.col_type,
        col_order=col_order,
        budget=q.budget,
        web_search=q.web_search,
        domain_context=q.domain_context,
        expected_format=q.expected_format,
        is_followup=q.is_followup,
    ))
    for md in matrix.matrix_documents:
        db.add(Cell(
            id=str(uuid.uuid4()),
            matrix_id=matrix_id,
            doc_id=md.doc_id,
            question_id=question_id,
            status="idle",
        ))

    await db.commit()
    db.expire_all()
    result = await db.execute(
        select(Matrix)
        .where(Matrix.id == matrix_id)
        .options(
            selectinload(Matrix.questions),
            selectinload(Matrix.matrix_documents),
            selectinload(Matrix.cells),
        )
    )
    return result.scalar_one()


@router.post("/{matrix_id}/run")
async def run_matrix(
    matrix_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Matrix).where(Matrix.id == matrix_id).options(selectinload(Matrix.cells))
    )
    matrix = result.scalar_one_or_none()
    if not matrix:
        raise HTTPException(status_code=404, detail="Matrix not found")

    from app.workers.tasks import resolve_cell_task

    dispatched = 0
    for cell in matrix.cells:
        if cell.status in ("idle", "error", "not_found"):
            resolve_cell_task.delay(cell.id)
            cell.status = "running"
            dispatched += 1

    matrix.status = "running"
    await db.commit()
    return {"dispatched": dispatched, "matrix_id": matrix_id}


@router.post("/{matrix_id}/export/csv")
async def export_csv(
    matrix_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Matrix)
        .where(Matrix.id == matrix_id)
        .options(
            selectinload(Matrix.questions),
            selectinload(Matrix.cells),
            selectinload(Matrix.matrix_documents),
        )
    )
    matrix = result.scalar_one_or_none()
    if not matrix:
        raise HTTPException(status_code=404, detail="Matrix not found")

    doc_ids = [md.doc_id for md in matrix.matrix_documents]
    docs_result = await db.execute(select(Document).where(Document.id.in_(doc_ids)))
    docs = {d.id: d for d in docs_result.scalars()}

    cell_map = {(c.doc_id, c.question_id): c for c in matrix.cells}

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Document"] + [q.label for q in matrix.questions])

    for md in matrix.matrix_documents:
        doc = docs.get(md.doc_id)
        row = [doc.filename if doc else md.doc_id]
        for q in matrix.questions:
            cell = cell_map.get((md.doc_id, q.id))
            row.append(cell.value if cell and cell.value else "")
        writer.writerow(row)

    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=matrix_{matrix_id}.csv"},
    )
