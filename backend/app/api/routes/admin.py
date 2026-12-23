"""Admin Dashboard endpoints: RAG telemetry, retrieval quality metrics, users, documents, and error tracking."""

from collections import Counter
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.api.deps import require_admin
from app.core.cache import cache_service
from app.core.database import get_db
from app.models.entities import (
    Document,
    DocumentChunk,
    Medication,
    ProcessingError,
    RAGQueryLog,
    User,
)
from app.schemas.payloads import AdminDashboardStats, AdminUserUpdateRequest, UserResponse

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"])


@router.get("/stats", response_model=AdminDashboardStats)
def get_admin_dashboard_stats(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminDashboardStats:
    total_documents = db.query(func.count(Document.id)).scalar() or 0
    total_chunks = db.query(func.count(DocumentChunk.id)).scalar() or 0
    total_medications = db.query(func.count(Medication.id)).scalar() or 0
    total_users = db.query(func.count(User.id)).scalar() or 0
    total_queries = db.query(func.count(RAGQueryLog.id)).scalar() or 0
    unresolved_errors = (
        db.query(func.count(ProcessingError.id))
        .filter(ProcessingError.resolved.is_(False))
        .scalar()
        or 0
    )

    avg_latency = float(db.query(func.avg(RAGQueryLog.latency_ms)).scalar() or 0.0)
    avg_confidence = float(db.query(func.avg(RAGQueryLog.confidence_score)).scalar() or 0.0)

    # Documents grouped by authority
    auth_rows = (
        db.query(Document.source_authority, func.count(Document.id))
        .group_by(Document.source_authority)
        .all()
    )
    documents_by_authority = [
        {"authority": auth, "count": int(cnt)} for auth, cnt in auth_rows
    ]

    # Recent queries analysis
    recent_logs: List[RAGQueryLog] = (
        db.query(RAGQueryLog)
        .order_by(RAGQueryLog.created_at.desc())
        .limit(50)
        .all()
    )

    quality_buckets = Counter({"high": 0, "medium": 0, "low": 0, "insufficient": 0})
    safety_counter: Counter[str] = Counter()
    recent_latency_trend: List[Dict[str, Any]] = []

    for idx, log in enumerate(reversed(recent_logs), start=1):
        if log.confidence_score >= 0.68:
            quality_buckets["high"] += 1
        elif log.confidence_score >= 0.42:
            quality_buckets["medium"] += 1
        elif log.confidence_score >= 0.22:
            quality_buckets["low"] += 1
        else:
            quality_buckets["insufficient"] += 1

        for flag in log.safety_flags or []:
            code = flag.get("code", "OTHER") if isinstance(flag, dict) else str(flag)
            safety_counter[code] += 1

        recent_latency_trend.append(
            {
                "query_num": f"Q{idx}",
                "latency_ms": round(log.latency_ms, 1),
                "confidence": round(log.confidence_score * 100, 1),
                "semantic": round(log.top_semantic_score * 100, 1),
            }
        )

    queries_by_quality = [
        {"quality": k.capitalize(), "count": v} for k, v in quality_buckets.items()
    ]
    safety_triggers_breakdown = [
        {"flag": k, "count": v} for k, v in safety_counter.items()
    ]

    return AdminDashboardStats(
        total_documents=total_documents,
        total_chunks=total_chunks,
        total_medications=total_medications,
        total_users=total_users,
        total_queries=total_queries,
        unresolved_errors=unresolved_errors,
        avg_latency_ms=round(avg_latency, 2),
        avg_confidence_score=round(avg_confidence, 4),
        cache_hit_rate=cache_service.hit_rate,
        cache_backend=cache_service.backend_type,
        queries_by_quality=queries_by_quality,
        documents_by_authority=documents_by_authority,
        recent_latency_trend=recent_latency_trend[-20:],
        safety_triggers_breakdown=safety_triggers_breakdown,
    )


@router.get("/queries")
def list_rag_queries(
    limit: int = Query(default=40, ge=1, le=200),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    logs = (
        db.query(RAGQueryLog)
        .order_by(RAGQueryLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": log.id,
            "original_query": log.original_query,
            "rewritten_query": log.rewritten_query,
            "retrieval_mode": log.retrieval_mode,
            "language": log.language,
            "retrieved_chunks_count": log.retrieved_chunks_count,
            "top_semantic_score": log.top_semantic_score,
            "top_bm25_score": log.top_bm25_score,
            "top_rerank_score": log.top_rerank_score,
            "confidence_score": log.confidence_score,
            "latency_ms": log.latency_ms,
            "cache_hit": log.cache_hit,
            "safety_flags": log.safety_flags,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]


@router.get("/errors")
def list_processing_errors(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[Dict[str, Any]]:
    errors = (
        db.query(ProcessingError)
        .order_by(ProcessingError.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": err.id,
            "document_id": err.document_id,
            "filename": err.filename,
            "stage": err.stage,
            "error_message": err.error_message,
            "resolved": err.resolved,
            "created_at": err.created_at.isoformat(),
        }
        for err in errors
    ]


@router.patch("/errors/{error_id}/resolve")
def resolve_processing_error(
    error_id: str,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    err = db.query(ProcessingError).filter(ProcessingError.id == error_id).first()
    if err is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Error entry not found.")
    err.resolved = True
    db.commit()
    return {"id": err.id, "resolved": True}


@router.get("/users", response_model=List[UserResponse])
def list_users(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> List[UserResponse]:
    users = db.query(User).order_by(User.created_at.desc()).all()
    return [UserResponse.model_validate(u) for u in users]


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user_admin(
    user_id: str,
    payload: AdminUserUpdateRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserResponse:
    target = db.query(User).filter(User.id == user_id).first()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.id == current_admin.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own active session account.",
        )
    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    db.commit()
    db.refresh(target)
    return UserResponse.model_validate(target)
