"""Compact, high-signal section-aware semantic chunking for 12-field OpenFDA SPL drug notices."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple
from langchain_text_splitters import RecursiveCharacterTextSplitter


@dataclass
class OpenFDASectionChunk:
    chunk_index: int
    section_title: str
    page_number: int
    content: str
    contextualized_content: str
    metadata: Dict[str, Any]


# Canonical section titles aligned across retrieval filters, reranker, generator, evaluator, and UI
OPENFDA_CANONICAL_SECTIONS: List[Tuple[str, str]] = [
    ("indications", "Indications"),
    ("posology", "Posology & Dosage"),
    ("contraindications", "Contraindications"),
    ("warnings_precautions", "Warnings & Precautions"),
    ("side_effects", "Side Effects"),
    ("interactions", "Drug Interactions"),
    ("clinical_pharmacology", "Clinical Pharmacology"),
    ("pregnancy", "Pregnancy"),
    ("overdosage", "Overdosage"),
]


def compose_openfda_raw_document_text(parsed_record: Dict[str, Any]) -> str:
    """Assemble full structured verbatim OpenFDA label text from a normalized record."""
    brand = parsed_record.get("brand_name", "")
    generic = parsed_record.get("generic_name", "")
    ingredients = ", ".join(parsed_record.get("active_ingredients") or [])
    set_id = parsed_record.get("openfda_set_id") or "N/A"
    purpose = (parsed_record.get("purpose") or "").strip()

    blocks = [
        f"Brand Name: {brand}",
        f"Generic Name: {generic}",
        f"Active Ingredients: {ingredients}",
        f"Therapeutic Class: {parsed_record.get('therapeutic_class', '')}",
        f"Dosage Forms: {parsed_record.get('dosage_forms', '')}",
        f"OpenFDA SPL Set ID: {set_id}",
    ]
    if purpose:
        blocks.append(f"Purpose: {purpose}")

    for field_key, canonical_title in OPENFDA_CANONICAL_SECTIONS:
        body = (parsed_record.get(field_key) or "").strip()
        if body:
            blocks.append(f"\n{canonical_title}\n{body}")

    return "\n".join(blocks).strip()


def build_openfda_section_chunks(
    parsed_record: Dict[str, Any],
    document_title: str,
    kb_type: str = "openfda",
    max_chunks_per_section: int = 1,
    chunk_size: int = 900,
    compact_bulk: bool = False,
) -> List[OpenFDASectionChunk]:
    """
    Segment a parsed OpenFDA label into compact, section-isolated chunks (~4-7 high-signal chunks per medicine)
    with rich contextual headers so 200+ medicines index in <2s while preserving section-level retrieval accuracy.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=120,
        separators=["\n\n", "\n", ". ", "; ", " ", ""],
    )

    brand = parsed_record.get("brand_name", "").strip()
    generic = parsed_record.get("generic_name", "").strip()
    ingredients = parsed_record.get("active_ingredients") or []
    purpose = (parsed_record.get("purpose") or "").strip()
    set_id = parsed_record.get("openfda_set_id") or ""
    openfda_id = parsed_record.get("openfda_id") or ""
    pub_date = parsed_record.get("publication_date", "2025-01-01")
    version = parsed_record.get("version", "FDA-SPL-v1")
    authority = parsed_record.get("primary_source_authority", "OPENFDA_US")
    source_url = parsed_record.get("source_url") or ""

    chunks: List[OpenFDASectionChunk] = []
    chunk_idx = 0

    # 1. General Overview & Purpose chunk
    overview_lines = [
        f"Brand Name: {brand}",
        f"Generic Name: {generic}",
        f"Active Ingredients: {', '.join(ingredients) if ingredients else generic}",
        f"Therapeutic Class: {parsed_record.get('therapeutic_class', 'US FDA Drug Label')}",
        f"Dosage Forms: {parsed_record.get('dosage_forms', 'See Dosage & Administration')}",
    ]
    if purpose:
        overview_lines.append(f"Purpose: {purpose[:350]}")
    if set_id:
        overview_lines.append(f"OpenFDA Set ID: {set_id}")
    indications_preview = (parsed_record.get("indications") or "").strip()
    if indications_preview:
        overview_lines.append(f"Indications Summary: {indications_preview[:420]}")

    overview_body = "\n".join(overview_lines)
    overview_prefix = (
        f"[Document: {document_title} | Medication: {brand} ({generic}) | Source: {authority} "
        f"| SetID: {set_id or 'N/A'} | Date: {pub_date} | Version: {version} | KB: {kb_type} | Section: General Overview]\n"
    )
    base_meta = {
        "document_title": document_title,
        "source_authority": authority,
        "source_url": source_url,
        "original_language": "en",
        "publication_date": pub_date,
        "version": version,
        "language": "en",
        "medication_name": brand,
        "brand_name": brand,
        "generic_name": generic,
        "openfda_set_id": set_id,
        "openfda_id": openfda_id,
        "kb_type": kb_type,
    }

    if not compact_bulk:
        chunks.append(
            OpenFDASectionChunk(
                chunk_index=chunk_idx,
                section_title="General Overview",
                page_number=1,
                content=overview_body,
                contextualized_content=f"{overview_prefix}{overview_body}",
                metadata={**base_meta, "section_title": "General Overview"},
            )
        )
        chunk_idx += 1

    # 2. Clinical section chunks
    if compact_bulk:
        compact_groups: List[Tuple[str, List[str]]] = [
            ("Indications", ["indications", "purpose", "clinical_pharmacology"]),
            ("Posology & Dosage", ["posology"]),
            ("Warnings & Precautions", ["contraindications", "warnings_precautions", "pregnancy", "overdosage"]),
            ("Side Effects", ["side_effects", "interactions"]),
        ]
        for sec_order, (section_title, keys) in enumerate(compact_groups, start=1):
            parts = [(parsed_record.get(k) or "").strip() for k in keys if (parsed_record.get(k) or "").strip()]
            if not parts:
                continue
            merged_body = "\n".join(parts)[:chunk_size].strip()
            if len(merged_body) < 12:
                continue
            context_prefix = (
                f"[Document: {document_title} | Medication: {brand} ({generic}) | Source: {authority} "
                f"| SetID: {set_id or 'N/A'} | Date: {pub_date} | Version: {version} | KB: {kb_type} | Section: {section_title}]\n"
            )
            chunks.append(
                OpenFDASectionChunk(
                    chunk_index=chunk_idx,
                    section_title=section_title,
                    page_number=sec_order,
                    content=merged_body,
                    contextualized_content=f"{context_prefix}{merged_body}",
                    metadata={**base_meta, "section_title": section_title},
                )
            )
            chunk_idx += 1
        return chunks

    for sec_order, (field_key, section_title) in enumerate(OPENFDA_CANONICAL_SECTIONS, start=1):
        section_body = (parsed_record.get(field_key) or "").strip()
        if len(section_body) < 10:
            continue

        sub_texts = splitter.split_text(section_body)[:max_chunks_per_section]
        for sub in sub_texts:
            clean_sub = sub.strip()
            if len(clean_sub) < 12:
                continue
            context_prefix = (
                f"[Document: {document_title} | Medication: {brand} ({generic}) | Source: {authority} "
                f"| SetID: {set_id or 'N/A'} | Date: {pub_date} | Version: {version} | KB: {kb_type} | Section: {section_title}]\n"
            )
            chunks.append(
                OpenFDASectionChunk(
                    chunk_index=chunk_idx,
                    section_title=section_title,
                    page_number=sec_order,
                    content=clean_sub,
                    contextualized_content=f"{context_prefix}{clean_sub}",
                    metadata={**base_meta, "section_title": section_title},
                )
            )
            chunk_idx += 1

    return chunks
