"""Section 12 Live OpenFDA Drug Label API Ingestion (`/ingestion/start` & `/ingestion/openfda/sync`) & Runtime Status."""

from typing import Any, Dict, Optional, Tuple
from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.routes.session_auth import resolve_caller_context
from app.core.database import get_db
from app.embeddings.embedder import embedding_service
from app.generation.llm_generator import get_ollama_runtime_status
from app.ingestion.openfda_client import OPENFDA_LABEL_API_URL, sync_openfda_to_db
from app.models.entities import Document, DocumentChunk, Medication, User
from app.reranking.bge_reranker import reranker_service
from app.schemas.payloads import OpenFDASyncRequest, OpenFDASyncResponse

router = APIRouter(prefix="/ingestion", tags=["OpenFDA Live Ingestion & Runtime Status"])


@router.post("/start", response_model=OpenFDASyncResponse)
@router.post("/openfda/sync", response_model=OpenFDASyncResponse)
def sync_live_openfda_labels(
    payload: Optional[OpenFDASyncRequest] = Body(default=None),
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> OpenFDASyncResponse:
    """
    Fetch real drug labels live from https://api.fda.gov/drug/label.json with pagination (`limit`, `skip`)
    and index new 12-field SPL monographs into the MediRAG OpenFDA vector knowledge base.
    """
    current_user, _, _ = caller
    req = payload or OpenFDASyncRequest()
    try:
        return sync_openfda_to_db(
            db=db,
            query=req.query,
            limit=req.limit,
            skip=req.skip,
            uploaded_by=current_user.id,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Live OpenFDA API synchronization failed: {exc}",
        ) from exc


@router.get("/status")
def get_ingestion_kb_status(
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return dual Knowledge Base counts ('openfda' vs 'uploaded_pdf'), Ollama Llama 3 health, and active BGE models."""
    openfda_docs = (
        db.query(func.count(Document.id)).filter(Document.kb_type == "openfda").scalar() or 0
    )
    uploaded_pdf_docs = (
        db.query(func.count(Document.id)).filter(Document.kb_type == "uploaded_pdf").scalar() or 0
    )
    total_docs = int(openfda_docs) + int(uploaded_pdf_docs)

    openfda_chunks = (
        db.query(func.count(DocumentChunk.id))
        .join(Document, DocumentChunk.document_id == Document.id)
        .filter(Document.kb_type == "openfda")
        .scalar()
        or 0
    )
    uploaded_pdf_chunks = (
        db.query(func.count(DocumentChunk.id))
        .join(Document, DocumentChunk.document_id == Document.id)
        .filter(Document.kb_type == "uploaded_pdf")
        .scalar()
        or 0
    )
    total_chunks = int(openfda_chunks) + int(uploaded_pdf_chunks)
    total_meds = int(db.query(func.count(Medication.id)).scalar() or 0)

    latest_sync = (
        db.query(Medication.retrieved_at)
        .filter(Medication.retrieved_at.isnot(None))
        .order_by(Medication.updated_at.desc())
        .first()
    )
    last_synced_str = latest_sync[0] if latest_sync else None
    ollama_info = get_ollama_runtime_status()

    return {
        "source_api": OPENFDA_LABEL_API_URL,
        "total_medicines": total_meds,
        "total_medications": total_meds,
        "total_documents": total_docs,
        "total_chunks": total_chunks,
        "uploaded_pdfs": int(uploaded_pdf_docs),
        "openfda_documents": int(openfda_docs),
        "openfda_chunks": int(openfda_chunks),
        "uploaded_pdf_documents": int(uploaded_pdf_docs),
        "uploaded_pdf_chunks": int(uploaded_pdf_chunks),
        "ollama_status": ollama_info["ollama_status"],
        "ollama_reachable": ollama_info["ollama_reachable"],
        "ollama_model": ollama_info["ollama_model"],
        "ollama_base_url": ollama_info["ollama_base_url"],
        "generation_mode": ollama_info["generation_mode"],
        "embedding_model": embedding_service.model_label,
        "reranker_model": reranker_service.model_label,
        "last_ingestion_at": last_synced_str,
        "last_sync_at": last_synced_str,
        "openfda_kb": {
            "kb_type": "openfda",
            "medications_count": total_meds,
            "documents_count": int(openfda_docs),
            "chunks_count": int(openfda_chunks),
            "last_synced_at": last_synced_str,
        },
        "uploaded_pdf_kb": {
            "kb_type": "uploaded_pdf",
            "documents_count": int(uploaded_pdf_docs),
            "chunks_count": int(uploaded_pdf_chunks),
        },
    }
