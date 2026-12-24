"""Modular Hybrid Retrieval package (pgvector Semantic + BM25 Lexical + Query Rewriting)."""

from app.retrieval.bm25_search import compute_bm25_scores, tokenize_bm25
from app.retrieval.hybrid_retriever import RetrievedChunkCandidate, retrieve_candidates
from app.retrieval.query_rewriter import (
    KNOWN_DRUG_ALIASES,
    detect_query_intents,
    extract_drug_mentions,
    normalize_for_match,
    rewrite_contextual_query,
)

__all__ = [
    "KNOWN_DRUG_ALIASES",
    "RetrievedChunkCandidate",
    "compute_bm25_scores",
    "detect_query_intents",
    "extract_drug_mentions",
    "normalize_for_match",
    "retrieve_candidates",
    "rewrite_contextual_query",
    "tokenize_bm25",
]
