"""Section 12 Unified Pharmaceutical Search endpoint (`GET /api/search`)."""

from typing import Any, Dict, List, Literal, Optional, Tuple
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.routes.medications import query_medications_catalog
from app.api.routes.session_auth import resolve_caller_context
from app.core.database import get_db
from app.models.entities import User
from app.reranking.bge_reranker import reranker_service
from app.retrieval.hybrid_retriever import retrieve_candidates
from app.retrieval.query_rewriter import rewrite_contextual_query
from app.schemas.payloads import MedicationResponse

router = APIRouter(tags=["Unified Search"])


@router.get("/search")
def unified_pharmaceutical_search(
    q: str = Query(..., min_length=1, max_length=500, description="Medicine name, active ingredient, symptom, or clinical query"),
    section: Optional[str] = Query(default=None, description="Optional OpenFDA section filter"),
    kb_type: Literal["openfda", "uploaded_pdf", "all"] = Query(default="openfda"),
    mode: Literal["hybrid", "semantic", "keyword"] = Query(default="hybrid"),
    limit: int = Query(default=20, ge=1, le=100),
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Unified search returning matching OpenFDA medicines AND top hybrid-matched / BGE-reranked
    document chunks with scores, sections, page numbers, and DailyMed/OpenFDA provenance URLs.
    """
    user, session_id, _ = caller
    clean_q = q.strip()

    matched_meds: List[MedicationResponse] = []
    if kb_type in ("openfda", "all"):
        med_rows = query_medications_catalog(db=db, q=clean_q, limit=min(limit, 25))
        matched_meds = [MedicationResponse.model_validate(m) for m in med_rows]

    rewritten = rewrite_contextual_query(clean_q, [])
    raw_candidates = retrieve_candidates(
        db=db,
        query=rewritten,
        mode=mode,
        top_k=max(32, limit * 2),
        kb_type=kb_type,
        section_filter=section,
        owner_user_id=user.id,
        owner_session_id=session_id,
        enforce_upload_isolation=(kb_type in ("uploaded_pdf", "all")),
    )
    reranked, _, _ = reranker_service.rerank(
        original_query=clean_q,
        rewritten_query=rewritten,
        candidates=raw_candidates,
        top_k_override=min(limit, 20),
    )

    chunk_hits: List[Dict[str, Any]] = []
    for cand in reranked:
        doc = cand.document
        doc_meta = doc.extracted_metadata or {}
        prod_ids = doc_meta.get("product_identifiers") or {}
        src_url = doc.source_url or prod_ids.get("dailymed_url") or prod_ids.get("openfda_url")
        orig_lang = str(doc_meta.get("original_language") or doc.language or "en")
        chunk_hits.append(
            {
                "chunk_id": cand.chunk.id,
                "document_id": doc.id,
                "document_title": doc.title,
                "kb_type": getattr(doc, "kb_type", "openfda"),
                "section_title": cand.chunk.section_title,
                "page_number": cand.chunk.page_number,
                "excerpt": cand.chunk.content[:550],
                "score": cand.rerank_score,
                "rerank_score": cand.rerank_score,
                "semantic_score": cand.semantic_score,
                "bm25_score": cand.bm25_score,
                "source_authority": doc.source_authority,
                "source_url": src_url,
                "original_language": orig_lang,
            }
        )

    return {
        "query": clean_q,
        "rewritten_query": rewritten,
        "kb_type": kb_type,
        "section_filter": section or "all",
        "total_medicines": len(matched_meds),
        "total_chunks": len(chunk_hits),
        "medicines": matched_meds,
        "chunks": chunk_hits,
    }
