"""Hybrid Retriever combining pgvector Semantic Search, BM25 Keyword Search, Reciprocal Rank Fusion, and Metadata Filtering."""

from dataclasses import dataclass
import re
from typing import Dict, List, Literal, Optional
import numpy as np
from rank_bm25 import BM25Okapi
from sqlalchemy.orm import Session, joinedload
from app.core.config import get_settings
from app.models.entities import Document, DocumentChunk
from app.rag.embeddings import embedding_service

BM25_TOKENIZER = re.compile(r"[\w\u0600-\u06FFÀ-ÿ]+", flags=re.UNICODE)


@dataclass
class RetrievedChunkCandidate:
    chunk: DocumentChunk
    document: Document
    semantic_score: float
    bm25_score: float
    hybrid_score: float
    rerank_score: float = 0.0


def _tokenize_bm25(text: str) -> List[str]:
    return [tok.lower() for tok in BM25_TOKENIZER.findall(text) if len(tok) >= 2]


def retrieve_candidates(
    db: Session,
    query: str,
    mode: Literal["hybrid", "semantic", "keyword"] = "hybrid",
    top_k: Optional[int] = None,
    source_authority: Optional[str] = None,
    document_id: Optional[str] = None,
    medication_id: Optional[str] = None,
    language: Optional[str] = None,
) -> List[RetrievedChunkCandidate]:
    """
    Execute semantic search (pgvector cosine distance on PostgreSQL / vectorized NumPy cosine on SQLite),
    BM25 keyword search, or Reciprocal Rank Fusion hybrid search with metadata filtering.
    """
    settings = get_settings()
    k = top_k or settings.TOP_K_RETRIEVAL

    base_q = (
        db.query(DocumentChunk)
        .join(Document, DocumentChunk.document_id == Document.id)
        .options(joinedload(DocumentChunk.document))
        .filter(Document.status == "indexed")
    )

    if source_authority and source_authority.upper() != "ALL":
        base_q = base_q.filter(Document.source_authority == source_authority.upper())
    if document_id:
        base_q = base_q.filter(DocumentChunk.document_id == document_id)
    if medication_id:
        base_q = base_q.filter(DocumentChunk.medication_id == medication_id)
    if language and language.lower() != "all":
        # Only filter strictly by language if explicitly requested on single-doc scope;
        # otherwise multilingual RAG retrieves across official sources and synthesizes in user's language.
        pass

    chunks: List[DocumentChunk] = base_q.all()
    if not chunks:
        return []

    query_vec = embedding_service.embed_query(query)
    q_arr = np.asarray(query_vec, dtype=np.float32)
    q_norm = float(np.linalg.norm(q_arr)) or 1.0

    # 1. Semantic scores
    semantic_scores: Dict[str, float] = {}
    if settings.is_postgres and mode in ("hybrid", "semantic"):
        # Native pgvector cosine distance query on PostgreSQL
        try:
            pg_q = (
                db.query(
                    DocumentChunk.id,
                    (1.0 - DocumentChunk.embedding.cosine_distance(query_vec)).label("sim"),
                )
                .join(Document, DocumentChunk.document_id == Document.id)
                .filter(Document.status == "indexed")
            )
            if source_authority and source_authority.upper() != "ALL":
                pg_q = pg_q.filter(Document.source_authority == source_authority.upper())
            if document_id:
                pg_q = pg_q.filter(DocumentChunk.document_id == document_id)
            if medication_id:
                pg_q = pg_q.filter(DocumentChunk.medication_id == medication_id)
            for cid, sim in pg_q.all():
                semantic_scores[cid] = max(0.0, min(1.0, float(sim or 0.0)))
        except Exception:
            semantic_scores.clear()

    if not semantic_scores:
        for ch in chunks:
            if ch.embedding:
                c_arr = np.asarray(ch.embedding, dtype=np.float32)
                c_norm = float(np.linalg.norm(c_arr)) or 1.0
                cos_sim = float(np.dot(q_arr, c_arr) / (q_norm * c_norm))
                semantic_scores[ch.id] = max(0.0, min(1.0, cos_sim))
            else:
                semantic_scores[ch.id] = 0.0

    # 2. BM25 Keyword scores
    bm25_scores: Dict[str, float] = {ch.id: 0.0 for ch in chunks}
    query_tokens = _tokenize_bm25(query)
    if query_tokens and mode in ("hybrid", "keyword"):
        tokenized_corpus = [_tokenize_bm25(ch.contextualized_content) for ch in chunks]
        if any(tokenized_corpus):
            bm25 = BM25Okapi(tokenized_corpus)
            raw_scores = bm25.get_scores(query_tokens)
            max_bm25 = float(np.max(raw_scores)) if len(raw_scores) > 0 else 0.0
            for ch, raw_val in zip(chunks, raw_scores):
                norm_bm25 = float(raw_val / max_bm25) if max_bm25 > 0 else 0.0
                bm25_scores[ch.id] = max(0.0, min(1.0, norm_bm25))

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
