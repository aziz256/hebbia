import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.document import Document
from app.models.user import User
from app.schemas import DocumentOut
from app.auth import get_current_user
from app.services.document_parser import DocumentParser
from app.services.storage import upload_file, download_file

router = APIRouter(prefix="/api/documents", tags=["documents"])

ALLOWED_TYPES = {".pdf", ".xlsx", ".docx", ".pptx", ".csv", ".txt"}


@router.post("/upload", response_model=DocumentOut)
async def upload_document(
    workspace_id: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    content = await file.read()
    doc_id = str(uuid.uuid4())

    parser = DocumentParser(content, file.filename)
    page_count = parser.get_page_count()
    toc = parser.get_toc()

    storage_url = upload_file(content, doc_id, file.filename)

    doc = Document(
        id=doc_id,
        workspace_id=workspace_id,
        filename=file.filename,
        storage_url=storage_url,
        page_count=page_count,
        file_type=ext,
        toc=toc,
        parsed_at=datetime.now(timezone.utc),
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return doc


@router.get("/{doc_id}/page/{n}")
async def get_page(
    doc_id: str,
    n: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    content = download_file(doc.storage_url)
    parser = DocumentParser(content, doc.filename)
    return parser.get_page_text(n)


@router.post("/{doc_id}/grep")
async def grep_document(
    doc_id: str,
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    content = download_file(doc.storage_url)
    parser = DocumentParser(content, doc.filename)
    return parser.grep(body.get("query", ""))


@router.get("/{doc_id}/toc")
async def get_toc(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc.toc


@router.get("/{doc_id}/tables/{page}")
async def get_tables(
    doc_id: str,
    page: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    content = download_file(doc.storage_url)
    parser = DocumentParser(content, doc.filename)
    return parser.get_tables(page)
