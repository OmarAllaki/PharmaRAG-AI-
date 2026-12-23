"""Multilingual embedding generation using Sentence-Transformers with deterministic 384-d fallback."""

import hashlib
import logging
import re
from typing import List, Optional
import numpy as np
from app.core.config import get_settings

logger = logging.getLogger("pharmarag.embeddings")

TOKEN_PATTERN = re.compile(r"[\w\u0600-\u06FFÀ-ÿ]{2,}", flags=re.UNICODE)


class EmbeddingService:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._dim = self._settings.EMBEDDING_DIMENSION
        self._model = None
        self._load_attempted = False

    def _ensure_model(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True
        if self._settings.USE_LIGHTWEIGHT_EMBEDDINGS:
            logger.info("Using lightweight deterministic 384-d clinical hashing embeddings.")
            return
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self._settings.EMBEDDING_MODEL_NAME)
            logger.info("Loaded SentenceTransformer model: %s", self._settings.EMBEDDING_MODEL_NAME)
        except Exception as exc:
            self._model = None
            logger.warning(
                "SentenceTransformer unavailable offline (%s); falling back to deterministic 384-d multilingual clinical vectorizer.",
                exc,
            )

    def _deterministic_embed(self, text: str) -> List[float]:
        """
        Signed feature-hashing embedding over multilingual word unigrams, bigrams, and character 4-grams.
        Produces L2-normalized 384-d dense vectors suitable for cosine similarity across EN, FR, and AR.
        """
        vec = np.zeros(self._dim, dtype=np.float32)
        lowered = text.lower()
        tokens = TOKEN_PATTERN.findall(lowered)

        features: List[tuple[str, float]] = []
        for i, tok in enumerate(tokens):
            features.append((f"w:{tok}", 2.2))
            if i + 1 < len(tokens):
                features.append((f"bi:{tok}_{tokens[i + 1]}", 1.5))
            if len(tok) >= 4:
                for j in range(len(tok) - 3):
                    features.append((f"c4:{tok[j:j + 4]}", 0.65))

        if not features:
            features.append((f"raw:{lowered[:32]}", 1.0))

        for feat, weight in features:
            digest = hashlib.md5(feat.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "little") % self._dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return [round(float(x), 6) for x in vec.tolist()]

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        self._ensure_model()
        if self._model is not None:
            try:
                encoded = self._model.encode(
                    texts,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
                result: List[List[float]] = []
                for row in encoded:
                    arr = list(map(float, row.tolist()))
                    if len(arr) != self._dim:
                        padded = (arr + [0.0] * self._dim)[: self._dim]
                        result.append(padded)
                    else:
                        result.append(arr)
                return result
            except Exception as exc:
                logger.warning("SentenceTransformer encoding error (%s); using deterministic fallback.", exc)

        return [self._deterministic_embed(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        res = self.embed_texts([query])
        return res[0] if res else [0.0] * self._dim


embedding_service = EmbeddingService()
