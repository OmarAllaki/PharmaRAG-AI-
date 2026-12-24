"""User/Session-Isolated PDF & Document Knowledge Base Ingestor (kb_type='uploaded_pdf')."""

from __future__ import annotations

import hashlib
from typing import Optional
from sqlalchemy.orm import Session

from app.core.cache import cache_service
from app.models.entities import Document, Medication, SourceMetadata, UploadedFile
from app.rag.extractor import extract_text_from_bytes


def ingest_uploaded_pdf_document(
    db: Session,
    filename: str,
    file_bytes: bytes,
    title: Optional[str] = None,
    source_authority: str = "UPLOADED_PDF",
    source_url: Optional[str] = None,
    publication_date: str = "2025-01-01",
    version: str = "v1.0",
    language: str = "en",
    uploaded_by: Optional[str] = None,
    session_id: Optional[str] = None,
    linked_medication: Optional[Medication] = None,
) -> Document:
    """
    Ingest a user-uploaded PDF/DOCX/TXT document into the isolated 'uploaded_pdf' Knowledge Base,
    preserving exact PDF page numbers on chunks and creating UploadedFile & SourceMetadata audit records.
    """
    from app.rag.pipeline import ingest_pharmaceutical_document

    _, pages = extract_text_from_bytes(filename, file_bytes)
    page_count = max(1, len(pages))
    sha256_hash = hashlib.sha256(file_bytes).hexdigest()

    doc = ingest_pharmaceutical_document(
        db=db,
        filename=filename,
        file_bytes=file_bytes,
        title=title,
        source_authority=source_authority,
        source_url=source_url,
        publication_date=publication_date,
        version=version,
        language=language,
        uploaded_by=uploaded_by,
        linked_medication=linked_medication,
    )
    doc.kb_type = "uploaded_pdf"
    meta = dict(doc.extracted_metadata or {})
    meta.update(
        {
            "kb_type": "uploaded_pdf",
            "user_id": uploaded_by,
            "session_id": session_id,
            "page_count": page_count,
            "sha256_hash": sha256_hash,
            "original_language": language,
        }
    )
    doc.extracted_metadata = meta

    for ch in doc.chunks:
        c_meta = dict(ch.metadata_json or {})
        c_meta.update(
            {
                "kb_type": "uploaded_pdf",
                "user_id": uploaded_by,
                "session_id": session_id,
                "original_language": language,
            }
        )
        ch.metadata_json = c_meta

    db.add(
        UploadedFile(
            user_id=uploaded_by,
            session_id=session_id,
            document_id=doc.id,
            original_filename=filename,
            file_size_bytes=len(file_bytes),
            page_count=page_count,
            sha256_hash=sha256_hash,
        )
    )
    db.add(
        SourceMetadata(
            document_id=doc.id,
            source_name="UserPDF",
            source_url=source_url,
            original_language=language,
            regulatory_jurisdiction="USER_UPLOAD",
            retrieval_metadata={"page_count": page_count, "sha256_hash": sha256_hash},
        )
    )

    db.commit()
    db.refresh(doc)
    cache_service.invalidate_prefix("pharmarag:rag:")
    return doc
