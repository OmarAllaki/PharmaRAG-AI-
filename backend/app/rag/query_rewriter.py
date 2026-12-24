"""Backward-compatible query rewriter bridge re-exporting from app.retrieval.query_rewriter."""

from app.retrieval.query_rewriter import (
    CLINICAL_INTENT_SYNONYMS,
    INTENT_DEFINITIONS,
    KNOWN_DRUG_ALIASES,
    PRONOUN_TRIGGERS,
    alias_matches_text,
    detect_query_intents,
    extract_drug_mentions,
    normalize_for_match,
    rewrite_contextual_query,
    strip_accents,
)

__all__ = [
    "CLINICAL_INTENT_SYNONYMS",
    "INTENT_DEFINITIONS",
    "KNOWN_DRUG_ALIASES",
    "PRONOUN_TRIGGERS",
    "alias_matches_text",
    "detect_query_intents",
    "extract_drug_mentions",
    "normalize_for_match",
    "rewrite_contextual_query",
    "strip_accents",
]
