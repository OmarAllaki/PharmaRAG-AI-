"""BM25 Okapi lexical search engine over contextualized pharmaceutical chunks."""

import re
from typing import Dict, List
import numpy as np
from rank_bm25 import BM25Okapi
from app.models.entities import DocumentChunk

BM25_TOKENIZER = re.compile(r"[\w\u0600-\u06FFÀ-ÿ]+", flags=re.UNICODE)


def tokenize_bm25(text: str) -> List[str]:
    return [tok.lower() for tok in BM25_TOKENIZER.findall(text or "") if len(tok) >= 2]


def compute_bm25_scores(query: str, chunks: List[DocumentChunk]) -> Dict[str, float]:
    """Compute normalized [0, 1] BM25Okapi lexical relevance scores across candidate chunks."""
    scores: Dict[str, float] = {ch.id: 0.0 for ch in chunks}
    query_tokens = tokenize_bm25(query)
    if not query_tokens or not chunks:
        return scores

    tokenized_corpus = [tokenize_bm25(ch.contextualized_content) for ch in chunks]
    if not any(tokenized_corpus):
        return scores

    bm25 = BM25Okapi(tokenized_corpus)
    raw_scores = bm25.get_scores(query_tokens)
    max_bm25 = float(np.max(raw_scores)) if len(raw_scores) > 0 else 0.0
    if max_bm25 <= 0.0:
        return scores

    for ch, raw_val in zip(chunks, raw_scores):
        norm_bm25 = float(raw_val / max_bm25)
        scores[ch.id] = max(0.0, min(1.0, norm_bm25))
    return scores
