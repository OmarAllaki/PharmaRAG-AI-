"""Intelligent section-aware chunking with contextual retrieval headers."""

from dataclasses import dataclass
from typing import Dict, List, Tuple
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.core.config import get_settings
from app.rag.extractor import segment_into_clinical_sections


@dataclass
class ProcessedChunk:
    chunk_index: int
    section_title: str
    page_number: int
    content: str
    contextualized_content: str
    metadata: Dict[str, str]


def build_intelligent_chunks(
    pages: List[Tuple[int, str]],
    document_title: str,
    source_authority: str,
    publication_date: str,
    version: str,
    language: str,
    medication_name: str = "",
) -> List[ProcessedChunk]:
    """
    Split pharmaceutical pages by clinical section first, then via RecursiveCharacterTextSplitter,
    and prepend rich document & section context for Contextual Retrieval.
    """
    settings = get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", "؛ ", "। ", " ", ""],
    )

    chunks: List[ProcessedChunk] = []
    chunk_idx = 0

    for page_num, page_text in pages:
        section_map = segment_into_clinical_sections(page_text)
        if not section_map:
            section_map = {"General Information": page_text}

        for section_title, section_body in section_map.items():
            sub_texts = splitter.split_text(section_body)
            for sub in sub_texts:
                clean_sub = sub.strip()
                if len(clean_sub) < 15:
                    continue
                med_label = f" | Medication: {medication_name}" if medication_name else ""
                context_prefix = (
                    f"[Document: {document_title}{med_label} | Source: {source_authority} "
                    f"| Date: {publication_date} | Version: {version} | Section: {section_title}]\n"
                )
                contextualized = f"{context_prefix}{clean_sub}"
                chunks.append(
                    ProcessedChunk(
                        chunk_index=chunk_idx,
                        section_title=section_title,
                        page_number=page_num,
                        content=clean_sub,
                        contextualized_content=contextualized,
                        metadata={
                            "document_title": document_title,
                            "source_authority": source_authority,
                            "publication_date": publication_date,
                            "version": version,
                            "language": language,
                            "section_title": section_title,
                            "medication_name": medication_name,
                        },
                    )
                )
                chunk_idx += 1

    return chunks
