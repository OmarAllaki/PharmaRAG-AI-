"""Document Upload, Inspection, Grounded Summarization, and Management endpoints."""

import os
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.cache import cache_service
from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import Document, User
from app.rag.pipeline import ingest_pharmaceutical_document, summarize_pharmaceutical_document
from app.schemas.payloads import (
    DocumentBrief,
    DocumentDetailResponse,
    DocumentSummarizeRequest,
    DocumentSummaryResponse,
)

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentDetailResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    source_authority: str = Form(default="LEAFLET"),
    publication_date: str = Form(default="2025-01-01"),
    version: str = Form(default="v1.0"),
    language: str = Form(default="en"),
    source_url: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    settings = get_settings()
    filename = os.path.basename(file.filename or "uploaded_document.txt")
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ("pdf", "docx", "txt"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF, DOCX, and TXT pharmaceutical documents are supported.",
        )

    file_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_disk_path = upload_dir / f"{current_user.id[:8]}_{filename}"
    safe_disk_path.write_bytes(file_bytes)

    try:
        doc = ingest_pharmaceutical_document(
            db=db,
            filename=filename,
            file_bytes=file_bytes,
            title=title,
            source_authority=source_authority,
            source_url=source_url,
            publication_date=publication_date,
            version=version,
            language=language if language in ("en", "fr", "ar") else "en",
            uploaded_by=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return DocumentDetailResponse.model_validate(doc)


@router.get("", response_model=List[DocumentBrief])
def list_documents(
    authority: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> List[DocumentBrief]:
    query = db.query(Document)
    if authority and authority.upper() != "ALL":
        query = query.filter(Document.source_authority == authority.upper())
    if language and language.lower() != "all":
        query = query.filter(Document.language == language.lower())
    if status_filter and status_filter.lower() != "all":
        query = query.filter(Document.status == status_filter.lower())

    docs = query.order_by(Document.created_at.desc()).all()
    return [DocumentBrief.model_validate(d) for d in docs]


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document_detail(document_id: str, db: Session = Depends(get_db)) -> DocumentDetailResponse:
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return DocumentDetailResponse.model_validate(doc)


@router.post("/{document_id}/summarize", response_model=DocumentSummaryResponse)
def summarize_document_endpoint(
    document_id: str,
    payload: DocumentSummarizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentSummaryResponse:
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return summarize_pharmaceutical_document(db=db, document=doc, language=payload.language)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if current_user.role != "admin" and doc.uploaded_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators or the uploader can delete this document.",
        )
    db.delete(doc)
    db.commit()
    cache_service.invalidate_prefix("pharmarag:rag:")
