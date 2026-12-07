from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import VALID_DEPARTMENTS, Document, DocumentChunk, User
from app.schemas import ChunkExcerptOut, DocumentOut
from app.security import get_current_user, require_admin
from app.services.ingestion import ingest_document

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DocumentOut]:
    """List only metadata of documents inside the user's authorized departments."""
    stmt = (
        select(Document)
        .where(Document.department.in_(user.allowed_departments))
        .order_by(Document.department.asc(), Document.title.asc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [DocumentOut.model_validate(d) for d in rows]


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    department: str = Form(...),
    title: str | None = Form(default=None),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> DocumentOut:
    """Admin-only ingestion of .pdf, .md, or .txt documents tagged with a department."""
    dept = department.strip().lower()
    if dept not in VALID_DEPARTMENTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Department must be one of: {', '.join(VALID_DEPARTMENTS)}",
        )

    filename = (file.filename or "untitled.txt").strip()
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext not in {"pdf", "md", "markdown", "txt"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Upload .pdf, .md, or .txt files only.",
        )

    raw_bytes = await file.read()
    max_bytes = get_settings().max_upload_size_mb * 1024 * 1024
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {get_settings().max_upload_size_mb} MB.",
        )

    try:
        doc = await ingest_document(
            db,
            filename=filename,
            content_type=file.content_type or "text/plain",
            raw_bytes=raw_bytes,
            department=dept,
            title=title.strip() if title and title.strip() else None,
            uploaded_by_id=admin.id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return DocumentOut.model_validate(doc)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> None:
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    await db.delete(doc)
    await db.commit()


@router.get("/chunks/{chunk_id}", response_model=ChunkExcerptOut)
async def get_chunk_excerpt(
    chunk_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChunkExcerptOut:
    """Return a single authorized chunk excerpt for citation inspection. Never exposes raw files."""
    stmt = (
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(DocumentChunk.id == chunk_id)
    )
    row = (await db.execute(stmt)).one_or_none()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source excerpt not found.",
        )

    chunk, doc = row
    if doc.department not in user.allowed_departments:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view excerpts from this department.",
        )

    return ChunkExcerptOut(
        chunk_id=chunk.id,
        document_id=doc.id,
        document_title=doc.title,
        filename=doc.filename,
        department=doc.department,
        section_label=chunk.section_label,
        page_number=chunk.page_number,
        content=chunk.content,
        token_count=chunk.token_count,
    )
