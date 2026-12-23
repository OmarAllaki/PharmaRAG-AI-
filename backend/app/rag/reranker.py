"""Cross-Encoder & Clinical Section Relevance Reranker with calibrated confidence scoring."""

import logging
import math
import re
from typing import List, Literal, Tuple
from app.core.config import get_settings
from app.rag.query_rewriter import KNOWN_DRUG_ALIASES, extract_drug_mentions
from app.rag.retriever import RetrievedChunkCandidate

logger = logging.getLogger("pharmarag.reranker")

WORD_RE = re.compile(r"[\w\u0600-\u06FFÀ-ÿ]{3,}", flags=re.UNICODE)
STOPWORDS = {
    "what", "are", "the", "for", "this", "that", "with", "from", "and", "can", "how", "does",
    "medication", "medicine", "drug", "used", "about", "its", "les", "des", "est", "que",
    "quoi", "quels", "quelles", "sont", "dans", "pour", "avec", "sur", "une", "médicament",
    "ما", "هي", "ماهي", "هذا", "الدواء", "عن", "في", "من", "على", "هل",
    "when", "where", "which", "who", "whom", "whose", "should", "could", "would", "have", "has",
    "there", "any", "between", "two", "medications", "drugs", "official", "leaflet", "notice",
}

GENERIC_CLINICAL_WORDS = {
    "dosage", "doses", "dose", "posology", "posologie", "exact", "maximum", "daily", "adult",
    "adults", "children", "child", "tablet", "tablets", "capsule", "capsules", "oral", "take",
    "taking", "indication", "indications", "contraindication", "contraindications", "contre",
    "side", "effect", "effects", "adverse", "reactions", "reaction", "known", "common", "rare",
    "warning", "warnings", "precaution", "precautions", "interaction", "interactions", "combine",
    "combining", "mix", "mixing", "together", "difference", "mentioned", "documented", "listed",
    "pain", "fever", "headache", "infection", "treatment", "treat", "symptom", "symptoms",
    "effets", "indésirables", "secondaires", "précautions", "mises", "garde", "prendre",
    "douleur", "fièvre", "traitement", "الجرعة", "الأعراض", "الجانبية", "موانع", "الاستعمال",
    "دواعي", "التفاعلات", "الدوائية", "تحذيرات", "احتياطات",
}

SECTION_BOOST_MAP = [
    (["contraindication", "contre-indication", "not take", "pregnant", "grossesse", "موانع"], "Contraindications"),
    (["side effect", "adverse", "indésirable", "secondaire", "الأعراض", "الآثار"], "Side Effects"),
    (["dosage", "dose", "posolog", "take", "prendre", "الجرعة"], "Posology & Dosage"),
    (["used for", "indication", "treat", "sert", "utilisé", "دواعي"], "Indications"),
    (["precaution", "warning", "précaution", "garde", "تحذيرات", "احتياطات"], "Warnings & Precautions"),
    (["interaction", "combine", "mix", "associer", "تفاعل"], "Drug Interactions"),
]


class RerankerService:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._cross_encoder = None
        self._load_attempted = False

    def _ensure_model(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True
        if self._settings.USE_LIGHTWEIGHT_EMBEDDINGS:
            return
        try:
            from sentence_transformers import CrossEncoder

            self._cross_encoder = CrossEncoder(self._settings.RERANKER_MODEL_NAME)
            logger.info("Loaded CrossEncoder reranker: %s", self._settings.RERANKER_MODEL_NAME)
        except Exception as exc:
            self._cross_encoder = None
            logger.warning("CrossEncoder unavailable offline (%s); using calibrated clinical reranker.", exc)

    def rerank(
        self,
        original_query: str,
        rewritten_query: str,
        candidates: List[RetrievedChunkCandidate],
    ) -> Tuple[List[RetrievedChunkCandidate], float, Literal["high", "medium", "low", "insufficient"]]:
        if not candidates:
            return [], 0.0, "insufficient"

        self._ensure_model()
        top_n = self._settings.TOP_K_RERANK

        q_lower = rewritten_query.lower()
        q_drugs = extract_drug_mentions(rewritten_query)
        raw_q_terms = [
            w.lower()
            for w in WORD_RE.findall(original_query)
            if w.lower() not in STOPWORDS
        ]
        specific_subject_terms = [
            t for t in raw_q_terms if t not in GENERIC_CLINICAL_WORDS
        ]

        ce_probs: List[float] = []
        if self._cross_encoder is not None:
            try:
                pairs = [(original_query, c.chunk.contextualized_content) for c in candidates]
                logits = self._cross_encoder.predict(pairs)
                ce_probs = [1.0 / (1.0 + math.exp(-float(val))) for val in logits]
            except Exception:
                ce_probs = []

        for idx, cand in enumerate(candidates):
            chunk_lower = cand.chunk.contextualized_content.lower()

            # Entity precision check: prevent returning Medication A's leaflet when user asked about unknown Medication B
            subject_missing = False
            entity_score = 0.5
            if q_drugs:
                matched_drugs = sum(
                    1
                    for drug in q_drugs
                    if any(alias in chunk_lower for alias in KNOWN_DRUG_ALIASES.get(drug, [drug]))
                )
                if matched_drugs > 0:
                    entity_score = 1.0
                else:
                    entity_score = 0.02
                    subject_missing = True
            elif specific_subject_terms:
                subject_hits = sum(1 for t in specific_subject_terms if t in chunk_lower)
                entity_score = subject_hits / len(specific_subject_terms)
                if subject_hits == 0:
                    entity_score = 0.02
                    subject_missing = True
            elif raw_q_terms:
                term_hits = sum(1 for t in raw_q_terms if t in chunk_lower)
                entity_score = term_hits / len(raw_q_terms)
                if term_hits == 0 and cand.bm25_score < 0.05:
                    entity_score = 0.04
                    subject_missing = True

            # Section intent alignment boost (only applied when subject is present!)
            section_boost = 0.0
            if not subject_missing:
                for triggers, target_section in SECTION_BOOST_MAP:
                    if any(trig in q_lower for trig in triggers):
                        if target_section.lower() in cand.chunk.section_title.lower():
                            section_boost = 0.18
                        break

            lexical_overlap = 0.0
            if raw_q_terms:
                lexical_overlap = sum(1 for t in raw_q_terms if t in chunk_lower) / len(raw_q_terms)

            clinical_score = (
                0.45 * cand.hybrid_score
                + 0.35 * entity_score
                + 0.20 * lexical_overlap
                + section_boost
            )

            if subject_missing:
                clinical_score = min(clinical_score * 0.15, 0.08)

            if ce_probs:
                final_score = 0.55 * ce_probs[idx] + 0.45 * clinical_score
                if subject_missing:
                    final_score = min(final_score * 0.2, 0.09)
            else:
                final_score = clinical_score

            cand.rerank_score = round(max(0.0, min(1.0, final_score)), 4)

        candidates.sort(key=lambda c: c.rerank_score, reverse=True)
        selected = [c for c in candidates[:top_n] if c.rerank_score >= self._settings.MIN_CONFIDENCE_THRESHOLD]

        if not selected:
            top_raw = candidates[0].rerank_score if candidates else 0.0
            return [], round(top_raw, 4), "insufficient"

        top_score = selected[0].rerank_score
        mean_top = sum(c.rerank_score for c in selected[: min(3, len(selected))]) / min(3, len(selected))
        confidence = round(min(0.99, 0.65 * top_score + 0.35 * mean_top), 4)

        if confidence >= 0.68:
            quality: Literal["high", "medium", "low", "insufficient"] = "high"
        elif confidence >= 0.42:
            quality = "medium"
        elif confidence >= self._settings.MIN_CONFIDENCE_THRESHOLD:
            quality = "low"
        else:
            quality = "insufficient"

        return selected, confidence, quality


reranker_service = RerankerService()
