"""BAAI/bge-m3 Sentence-Transformers Embedding Engine with fast deterministic 384-d clinical hashing fallback."""

import hashlib
import logging
import os
import re
from typing import List
import numpy as np
from app.core.config import get_settings

logger = logging.getLogger("medirag.embeddings")

DEFAULT_BGE_EMBEDDING_MODEL = "BAAI/bge-m3"
TOKEN_PATTERN = re.compile(r"[\w\u0600-\u06FFÀ-ÿ]{2,}", flags=re.UNICODE)


class EmbeddingService:
    """
    Multilingual dense vector embedder configured for BAAI/bge-m3.
    Projects dense embeddings to 384-d (matching pgvector Vector(384)) and provides
    an instant (<2ms) deterministic L2-normalized 384-d multilingual clinical vectorizer
    when USE_LIGHTWEIGHT_EMBEDDINGS=true or when weights are not cached locally.
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._dim = self._settings.EMBEDDING_DIMENSION
        configured = os.environ.get("BGE_EMBEDDING_MODEL", "").strip()
        if not configured:
            raw_cfg = (self._settings.EMBEDDING_MODEL_NAME or "").strip()
            configured = (
                DEFAULT_BGE_EMBEDDING_MODEL
                if not raw_cfg or "MiniLM" in raw_cfg
                else raw_cfg
            )
        self.configured_model_name: str = configured
        self._model = None
        self._load_attempted = False
        self._using_fallback = True

    @property
    def model_label(self) -> str:
        if not self._load_attempted and self._settings.USE_LIGHTWEIGHT_EMBEDDINGS:
            return f"{self.configured_model_name} (384-d lightweight clinical)"
        if self._model is not None and not self._using_fallback:
            return self.configured_model_name
        return f"{self.configured_model_name} (384-d lightweight clinical)"

    def _ensure_model(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True
        if self._settings.USE_LIGHTWEIGHT_EMBEDDINGS:
            self._using_fallback = True
            logger.info("Using lightweight deterministic 384-d clinical embeddings (%s profile).", self.configured_model_name)
            return
        try:
            from sentence_transformers import SentenceTransformer

            allow_remote = os.environ.get("ENABLE_HF_REMOTE_DOWNLOAD", "").strip().lower() in ("1", "true", "yes")
            self._model = SentenceTransformer(self.configured_model_name, local_files_only=not allow_remote)
            self._using_fallback = False
            logger.info("Loaded SentenceTransformer model: %s", self.configured_model_name)
        except Exception as exc:
            self._model = None
            self._using_fallback = True
            logger.info(
                "Model '%s' not cached locally (%s); using fast deterministic 384-d multilingual clinical vectorizer.",
                self.configured_model_name,
                type(exc).__name__,
            )

    def _deterministic_embed(self, text: str) -> List[float]:
        """
        Signed feature-hashing embedding over multilingual word unigrams, bigrams, and character 4-grams.
        Produces L2-normalized 384-d dense vectors suitable for cosine similarity across EN, FR, and AR.
        """
        vec = np.zeros(self._dim, dtype=np.float32)
        lowered = (text or "").lower()
        tokens = TOKEN_PATTERN.findall(lowered)

        features: List[tuple[str, float]] = []
        for i, tok in enumerate(tokens):
            features.append((f"w:{tok}", 2.2))
            if i + 1 < len(tokens):
                features.append((f"bi:{tok}_{tokens[i + 1]}", 1.5))
            if len(tok) >= 4:
                for j in range(min(12, len(tok) - 3)):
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

    def _fit_dimension(self, arr: List[float]) -> List[float]:
        if len(arr) == self._dim:
            return arr
        vec = np.asarray(arr, dtype=np.float32)
        if len(vec) > self._dim:
            folded = np.zeros(self._dim, dtype=np.float32)
            for idx, val in enumerate(vec):
                folded[idx % self._dim] += float(val)
            norm = float(np.linalg.norm(folded))
            if norm > 0:
                folded /= norm
            return [round(float(x), 6) for x in folded.tolist()]
        padded = np.zeros(self._dim, dtype=np.float32)
        padded[: len(vec)] = vec
        norm = float(np.linalg.norm(padded))
        if norm > 0:
            padded /= norm
        return [round(float(x), 6) for x in padded.tolist()]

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
                return [self._fit_dimension(list(map(float, row.tolist()))) for row in encoded]
            except Exception as exc:
                logger.warning("SentenceTransformer encoding error (%s); using deterministic fallback.", exc)

        return [self._deterministic_embed(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        res = self.embed_texts([query])
        return res[0] if res else [0.0] * self._dim


embedding_service = EmbeddingService()
