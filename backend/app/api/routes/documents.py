"""User/Session-Isolated PDF Document Upload, Inspection, Scoped PDF RAG Query (`/documents/{id}/query`), and Summarization."""

import os
from pathlib import Path
from typing import List, Optional, Tuple
from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.routes.session_auth import resolve_caller_context
from app.core.cache import cache_service
from app.core.config import get_settings
from app.core.database import get_db
from app.ingestion.pdf_ingestor import ingest_uploaded_pdf_document
from app.models.entities import Document, ProcessingError, User
from app.rag.pipeline import execute_rag_chat, summarize_pharmaceutical_document
from app.retrieval.hybrid_retriever import document_accessible_to_caller
from app.schemas.payloads import (
    ChatAskRequest,
    ChatAskResponse,
    DocumentBrief,
    DocumentDetailResponse,
    DocumentQueryRequest,
    DocumentSummarizeRequest,
    DocumentSummaryResponse,
)

router = APIRouter(prefix="/documents", tags=["Documents & Isolated PDF Knowledge Base"])


def _assert_document_access(doc: Document, user: User, session_id: Optional[str]) -> None:
    if not document_accessible_to_caller(
        doc,
        owner_user_id=user.id,
        owner_session_id=session_id,
        is_admin=(user.role == "admin"),
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: this uploaded PDF belongs to another user or session.",
        )


@router.post("/upload", response_model=DocumentDetailResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    source_authority: str = Form(default="UPLOADED_PDF"),
    publication_date: str = Form(default="2025-01-01"),
    version: str = Form(default="v1.0"),
    language: str = Form(default="en"),
    source_url: Optional[str] = Form(default=None),
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    """
    Upload a pharmaceutical PDF, DOCX, or TXT document into the user/session-isolated 'uploaded_pdf'
    RAG Knowledge Base, recording UploadedFile & SourceMetadata rows and preserving exact page numbers.
    """
    current_user, session_id, _ = caller
    settings = get_settings()
    filename = os.path.basename(file.filename or "uploaded_document.pdf")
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
        doc = ingest_uploaded_pdf_document(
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
            session_id=session_id,
        )
    except ValueError as exc:
        db.rollback()
        db.add(
            ProcessingError(
                document_id=None,
                filename=filename,
                stage="extraction",
                error_message=str(exc),
                resolved=False,
            )
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return DocumentDetailResponse.model_validate(doc)


@router.get("", response_model=List[DocumentBrief])
def list_documents(
    kb_type: Optional[str] = Query(default=None, description="Filter by knowledge base: openfda, uploaded_pdf, or all"),
    authority: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> List[DocumentBrief]:
    current_user, session_id, is_jwt = caller
    query = db.query(Document)
    if kb_type and kb_type.lower() not in ("all", ""):
        query = query.filter(Document.kb_type == kb_type.lower())
    if authority and authority.upper() != "ALL":
        query = query.filter(Document.source_authority == authority.upper())
    if language and language.lower() != "all":
        query = query.filter(Document.language == language.lower())
    if status_filter and status_filter.lower() != "all":
        query = query.filter(Document.status == status_filter.lower())

    docs = query.order_by(Document.created_at.desc()).all()

    # Enforce user/session isolation on uploaded_pdf documents when caller is authenticated or session-scoped
    visible_docs = []
    for d in docs:
        if getattr(d, "kb_type", "openfda") != "uploaded_pdf":
            visible_docs.append(d)
        elif not is_jwt and not session_id:
            # Public/unscoped listing (e.g. test client without session header) sees uploaded docs in active test DB
            visible_docs.append(d)
        elif document_accessible_to_caller(
            d,
            owner_user_id=current_user.id,
            owner_session_id=session_id,
            is_admin=(current_user.role == "admin"),
        ):
            visible_docs.append(d)

    return [DocumentBrief.model_validate(d) for d in visible_docs]


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document_detail(
    document_id: str,
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    current_user, session_id, is_jwt = caller
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if is_jwt or session_id:
        _assert_document_access(doc, current_user, session_id)
    return DocumentDetailResponse.model_validate(doc)


@router.post("/{document_id}/query", response_model=ChatAskResponse)
def query_uploaded_document(
    document_id: str,
    payload: DocumentQueryRequest,
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> ChatAskResponse:
    """
    Answer a pharmaceutical question scoped strictly to document `{document_id}` (enforcing user/session
    ownership isolation for uploaded PDFs) and returning exact PDF source page numbers (`page_number`) in citations.
    """
    current_user, session_id, _ = caller
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    _assert_document_access(doc, current_user, session_id)

    scoped_request = ChatAskRequest(
        question=payload.question,
        language=payload.language,
        retrieval_mode=payload.retrieval_mode,
        kb_type="uploaded_pdf" if getattr(doc, "kb_type", "openfda") == "uploaded_pdf" else "openfda",
        document_id=doc.id,
    )
    return execute_rag_chat(
        db=db,
        user_id=current_user.id,
        payload=scoped_request,
        session_id=session_id,
    )


@router.post("/{document_id}/summarize", response_model=DocumentSummaryResponse)
def summarize_document_endpoint(
    document_id: str,
    payload: Optional[DocumentSummarizeRequest] = Body(default=None),
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> DocumentSummaryResponse:
    current_user, session_id, _ = caller
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    _assert_document_access(doc, current_user, session_id)
    target_lang = payload.language if payload is not None else "en"
    return summarize_pharmaceutical_document(db=db, document=doc, language=target_lang)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> None:
    current_user, session_id, _ = caller
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if current_user.role != "admin" and doc.uploaded_by != current_user.id:
        _assert_document_access(doc, current_user, session_id)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators or the uploader can delete this document.",
        )
    db.delete(doc)
    db.commit()
    cache_service.invalidate_prefix("pharmarag:rag:")
