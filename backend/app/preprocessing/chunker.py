"""Découpage sémantique par rubrique en français pour les notices de médicaments."""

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


# Titres de rubriques 100 % en français clair
OPENFDA_CANONICAL_SECTIONS: List[Tuple[str, str]] = [
    ("indications", "Indications"),
    ("posology", "Posologie"),
    ("contraindications", "Contre-indications"),
    ("warnings_precautions", "Précautions"),
    ("interactions", "Interactions"),
    ("side_effects", "Effets indésirables"),
    ("pregnancy", "Grossesse"),
    ("overdosage", "Surdosage"),
]


def compose_openfda_raw_document_text(parsed_record: Dict[str, Any]) -> str:
    """Assemble le texte complet de la notice en français."""
    brand = (parsed_record.get("brand_name") or "").strip()
    generic = (parsed_record.get("generic_name") or "").strip()
    ingredients = ", ".join(parsed_record.get("active_ingredients") or [])
    purpose = (parsed_record.get("purpose") or "").strip()

    blocks = [
        f"Médicament : {brand}",
        f"Principe actif : {generic}",
        f"Substances actives : {ingredients}",
        f"Catégorie : {parsed_record.get('therapeutic_class', '')}",
        f"Formes et dosages : {parsed_record.get('dosage_forms', '')}",
    ]
    if purpose:
        blocks.append(f"Rôle : {purpose}")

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
    chunk_size: int = 1100,
    compact_bulk: bool = False,
) -> List[OpenFDASectionChunk]:
    """Découpe une notice en extraits clairs par rubrique française avec contexte du médicament."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=100,
        separators=["\n\n", "\n", ". ", " ; ", " ", ""],
    )

    brand = (parsed_record.get("brand_name") or "").strip()
    generic = (parsed_record.get("generic_name") or "").strip()
    ingredients = parsed_record.get("active_ingredients") or []
    purpose = (parsed_record.get("purpose") or "").strip()
    set_id = parsed_record.get("openfda_set_id") or ""
    openfda_id = parsed_record.get("openfda_id") or ""
    pub_date = parsed_record.get("publication_date", "2025-02-15")
    version = parsed_record.get("version", "Notice 2025")
    authority = parsed_record.get("primary_source_authority", "ANSM")
    source_url = parsed_record.get("source_url") or ""
    lang = parsed_record.get("language", "fr")

    chunks: List[OpenFDASectionChunk] = []
    chunk_idx = 0

    base_meta = {
        "document_title": document_title,
        "source_authority": authority,
        "source_url": source_url,
        "original_language": lang,
        "publication_date": pub_date,
        "version": version,
        "language": lang,
        "medication_name": brand,
        "brand_name": brand,
        "generic_name": generic,
        "openfda_set_id": set_id,
        "openfda_id": openfda_id,
        "kb_type": kb_type,
    }

    overview_lines = [
        f"Médicament : {brand} ({generic}).",
        f"Catégorie : {parsed_record.get('therapeutic_class', 'Médicament')}.",
        f"Substances actives : {', '.join(ingredients) if ingredients else generic}.",
        f"Formes et dosages : {parsed_record.get('dosage_forms', '')}.",
    ]
    if purpose:
        overview_lines.append(purpose)
    indications_preview = (parsed_record.get("indications") or "").strip()
    if indications_preview:
        overview_lines.append(indications_preview)

    overview_body = " ".join(overview_lines).strip()
    overview_prefix = f"[{document_title} | Médicament : {brand} ({generic}) | Rubrique : Présentation]\n"

    if not compact_bulk:
        chunks.append(
            OpenFDASectionChunk(
                chunk_index=chunk_idx,
                section_title="Présentation",
                page_number=1,
                content=overview_body,
                contextualized_content=f"{overview_prefix}{overview_body}",
                metadata={**base_meta, "section_title": "Présentation"},
            )
        )
        chunk_idx += 1

    for sec_order, (field_key, section_title) in enumerate(OPENFDA_CANONICAL_SECTIONS, start=1):
        section_body = (parsed_record.get(field_key) or "").strip()
        if field_key == "indications" and purpose and purpose not in section_body:
            section_body = f"{purpose} {section_body}".strip()
        if len(section_body) < 10:
            continue

        sub_texts = splitter.split_text(section_body)[:max_chunks_per_section]
        for sub in sub_texts:
            clean_sub = sub.strip()
            if len(clean_sub) < 10:
                continue
            context_prefix = (
                f"[{document_title} | Médicament : {brand} ({generic}) | Rubrique : {section_title}]\n"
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
