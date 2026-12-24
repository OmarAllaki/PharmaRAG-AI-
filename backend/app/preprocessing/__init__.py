"""OpenFDA SPL text normalization and compact section-aware chunking utilities."""

from app.preprocessing.chunker import (
    OPENFDA_CANONICAL_SECTIONS,
    OpenFDASectionChunk,
    build_openfda_section_chunks,
    compose_openfda_raw_document_text,
)
from app.preprocessing.normalizer import (
    clean_drug_display_name,
    extract_pregnancy_from_populations,
    format_effective_date,
    normalize_openfda_field,
    normalize_substance_key,
)

__all__ = [
    "OPENFDA_CANONICAL_SECTIONS",
    "OpenFDASectionChunk",
    "build_openfda_section_chunks",
    "clean_drug_display_name",
    "compose_openfda_raw_document_text",
    "extract_pregnancy_from_populations",
    "format_effective_date",
    "normalize_openfda_field",
    "normalize_substance_key",
]
