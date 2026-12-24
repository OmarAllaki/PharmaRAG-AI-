"""Hybrid Retriever combining pgvector BGE-M3 Semantic Search, BM25 Keyword Search, RRF Fusion, and KB/User Isolation."""

from dataclasses import dataclass
from typing import Dict, List, Literal, Optional
import numpy as np
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload
from app.core.config import get_settings
from app.embeddings.embedder import embedding_service
from app.models.entities import Document, DocumentChunk
from app.retrieval.bm25_search import compute_bm25_scores

SECTION_FILTER_SYNONYMS: Dict[str, List[str]] = {
    "présentation": ["Présentation", "General Overview", "Purpose"],
    "presentation": ["Présentation", "General Overview", "Purpose"],
    "purpose": ["Présentation", "Purpose", "General Overview"],
    "indications": ["Indications", "Présentation", "Indications & Usage"],
    "indications & usage": ["Indications", "Présentation"],
    "posologie": ["Posologie", "Posology & Dosage", "Dosage & Administration"],
    "posology": ["Posologie", "Posology & Dosage", "Dosage & Administration"],
    "posology & dosage": ["Posologie", "Posology & Dosage", "Dosage & Administration"],
    "dosage": ["Posologie", "Posology & Dosage", "Dosage & Administration"],
    "contre-indications": ["Contre-indications", "Contraindications"],
    "contraindications": ["Contre-indications", "Contraindications"],
    "précautions": ["Précautions", "Warnings & Precautions", "Précautions d'emploi"],
    "precautions": ["Précautions", "Warnings & Precautions", "Précautions d'emploi"],
    "warnings": ["Précautions", "Warnings & Precautions"],
    "warnings & precautions": ["Précautions", "Warnings & Precautions"],
    "effets indésirables": ["Effets indésirables", "Effets secondaires", "Side Effects", "Adverse Reactions"],
    "effets secondaires": ["Effets indésirables", "Effets secondaires", "Side Effects"],
    "side effects": ["Effets indésirables", "Side Effects", "Adverse Reactions"],
    "adverse reactions": ["Effets indésirables", "Side Effects", "Adverse Reactions"],
    "interactions": ["Interactions", "Drug Interactions", "Interactions médicamenteuses"],
    "drug interactions": ["Interactions", "Drug Interactions"],
    "grossesse": ["Grossesse", "Pregnancy", "Grossesse et allaitement"],
    "pregnancy": ["Grossesse", "Pregnancy", "Grossesse et allaitement"],
    "surdosage": ["Surdosage", "Overdosage"],
    "overdosage": ["Surdosage", "Overdosage"],
    "pharmacologie": ["Pharmacologie", "Clinical Pharmacology"],
    "clinical pharmacology": ["Pharmacologie", "Clinical Pharmacology"],
    "general overview": ["Présentation", "General Overview", "General Information"],
}


@dataclass
class RetrievedChunkCandidate:
    chunk: DocumentChunk
    document: Document
    semantic_score: float
    bm25_score: float
    hybrid_score: float
    rerank_score: float = 0.0


def _apply_filters(
    q_obj,
    source_authority: Optional[str],
    document_id: Optional[str],
    medication_id: Optional[str],
    kb_type: Optional[str],
    section_filter: Optional[str],
):
    if source_authority and source_authority.upper() != "ALL":
        q_obj = q_obj.filter(Document.source_authority == source_authority.upper())
    if document_id:
        q_obj = q_obj.filter(DocumentChunk.document_id == document_id)
    elif kb_type and kb_type.lower() not in ("all", "") and hasattr(Document, "kb_type"):
        q_obj = q_obj.filter(Document.kb_type == kb_type.lower())
    if medication_id:
        q_obj = q_obj.filter(DocumentChunk.medication_id == medication_id)
    if section_filter and section_filter.strip().lower() not in ("all", "all sections", "toutes", ""):
        sec_key = section_filter.strip().lower()
        variants = SECTION_FILTER_SYNONYMS.get(sec_key, [section_filter.strip()])
        q_obj = q_obj.filter(
            or_(*[DocumentChunk.section_title.ilike(f"%{v}%") for v in variants])
        )
    return q_obj


def document_accessible_to_caller(
    doc: Document,
    owner_user_id: Optional[str] = None,
    owner_session_id: Optional[str] = None,
    is_admin: bool = False,
) -> bool:
    """
    Enforce user/session ownership isolation for user-uploaded PDFs (`kb_type == 'uploaded_pdf'`).
    Official OpenFDA documents (`kb_type == 'openfda'`) are accessible to all users.
    """
    if getattr(doc, "kb_type", "openfda") != "uploaded_pdf":
        return True
    if is_admin and not owner_session_id:
        # Admin without a competing session filter can inspect uploaded documents unless owned by a different user
        if not doc.uploaded_by or doc.uploaded_by == owner_user_id:
            return True

    doc_meta = doc.extracted_metadata or {}
    doc_user_id = doc.uploaded_by or doc_meta.get("user_id")
    doc_session_id = doc_meta.get("session_id")

    # If document is tied to a specific session_id and caller passed a session_id, check match when user differs or is guest
    if doc_session_id and owner_session_id:
        if doc_session_id == owner_session_id:
            return True
        if not owner_user_id or (doc_user_id and doc_user_id != owner_user_id):
            return False

    if doc_user_id and owner_user_id:
        return doc_user_id == owner_user_id

    if doc_session_id and not owner_session_id and not owner_user_id:
        return False

    return True


def retrieve_candidates(
    db: Session,
    query: str,
    mode: Literal["hybrid", "semantic", "keyword"] = "hybrid",
    top_k: Optional[int] = None,
    source_authority: Optional[str] = None,
    document_id: Optional[str] = None,
    medication_id: Optional[str] = None,
    language: Optional[str] = None,
    kb_type: Optional[str] = "openfda",
    section_filter: Optional[str] = None,
    owner_user_id: Optional[str] = None,
    owner_session_id: Optional[str] = None,
    enforce_upload_isolation: bool = False,
) -> List[RetrievedChunkCandidate]:
    """
    Execute semantic search (pgvector cosine distance on PostgreSQL / vectorized NumPy cosine on SQLite),
    BM25 keyword search, or Reciprocal Rank Fusion hybrid search with Knowledge Base, Section & User Isolation filtering.
    """
    settings = get_settings()
    k = top_k or max(settings.TOP_K_RETRIEVAL * 5, 40)

    base_q = (
        db.query(DocumentChunk)
        .join(Document, DocumentChunk.document_id == Document.id)
        .options(joinedload(DocumentChunk.document))
        .filter(Document.status == "indexed")
    )
    base_q = _apply_filters(
        base_q,
        source_authority=source_authority,
        document_id=document_id,
        medication_id=medication_id,
        kb_type=kb_type,
        section_filter=section_filter,
    )

    chunks: List[DocumentChunk] = base_q.all()
    if enforce_upload_isolation and chunks:
        chunks = [
            ch
            for ch in chunks
            if document_accessible_to_caller(
                ch.document,
                owner_user_id=owner_user_id,
                owner_session_id=owner_session_id,
            )
        ]

    if not chunks:
        return []

    query_vec = embedding_service.embed_query(query)
    q_arr = np.asarray(query_vec, dtype=np.float32)
    q_norm = float(np.linalg.norm(q_arr)) or 1.0

    # 1. Semantic scores
    semantic_scores: Dict[str, float] = {}
    if settings.is_postgres and mode in ("hybrid", "semantic"):
        try:
            pg_q = (
                db.query(
                    DocumentChunk.id,
                    (1.0 - DocumentChunk.embedding.cosine_distance(query_vec)).label("sim"),
                )
                .join(Document, DocumentChunk.document_id == Document.id)
                .filter(Document.status == "indexed")
            )
            pg_q = _apply_filters(
                pg_q,
                source_authority=source_authority,
                document_id=document_id,
                medication_id=medication_id,
                kb_type=kb_type,
                section_filter=section_filter,
            )
            for cid, sim in pg_q.all():
                semantic_scores[cid] = max(0.0, min(1.0, float(sim or 0.0)))
        except Exception:
            semantic_scores.clear()

    if not semantic_scores:
        valid_ids: List[str] = []
        valid_vecs: List[List[float]] = []
        dim = len(query_vec)
        for ch in chunks:
            if ch.embedding and len(ch.embedding) == dim:
                valid_ids.append(ch.id)
                valid_vecs.append(ch.embedding)
            else:
                semantic_scores[ch.id] = 0.0

        if valid_vecs:
            mat = np.asarray(valid_vecs, dtype=np.float32)
            norms = np.linalg.norm(mat, axis=1)
            norms[norms == 0.0] = 1.0
            sims = np.dot(mat, q_arr) / (norms * q_norm)
            clipped = np.clip(sims, 0.0, 1.0)
            for cid, val in zip(valid_ids, clipped.tolist()):
                semantic_scores[cid] = float(val)

    # 2. BM25 Keyword scores
    if mode in ("hybrid", "keyword"):
        bm25_scores = compute_bm25_scores(query, chunks)
    else:
        bm25_scores = {ch.id: 0.0 for ch in chunks}

    # 3. Ranking & Reciprocal Rank Fusion (RRF)
    sem_ranked = sorted(chunks, key=lambda c: semantic_scores.get(c.id, 0.0), reverse=True)
    bm25_ranked = sorted(chunks, key=lambda c: bm25_scores.get(c.id, 0.0), reverse=True)

    sem_rank_map = {c.id: idx + 1 for idx, c in enumerate(sem_ranked)}
    bm25_rank_map = {c.id: idx + 1 for idx, c in enumerate(bm25_ranked)}

    rrf_k = 60.0
    alpha = settings.HYBRID_SEMANTIC_WEIGHT

    candidates: List[RetrievedChunkCandidate] = []
    for ch in chunks:
        s_score = semantic_scores.get(ch.id, 0.0)
        b_score = bm25_scores.get(ch.id, 0.0)

        if mode == "semantic":
            combined = s_score
        elif mode == "keyword":
            combined = b_score
        else:
            rrf = (alpha / (rrf_k + sem_rank_map[ch.id])) + ((1.0 - alpha) / (rrf_k + bm25_rank_map[ch.id]))
            linear = (alpha * s_score) + ((1.0 - alpha) * b_score)
            combined = 0.75 * linear + 0.25 * min(1.0, rrf * 35.0)

        candidates.append(
            RetrievedChunkCandidate(
                chunk=ch,
                document=ch.document,
                semantic_score=round(s_score, 4),
                bm25_score=round(b_score, 4),
                hybrid_score=round(combined, 4),
            )
        )

    candidates.sort(key=lambda item: item.hybrid_score, reverse=True)
    return candidates[:k]
