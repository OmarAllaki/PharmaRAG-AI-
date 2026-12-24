"""Initialisation rapide (<2s) des 64 notices de médicaments 100 % en français et des comptes par défaut."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import re
import time
import unicodedata
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.cache import cache_service
from app.core.config import get_settings
from app.core.security import hash_password
from app.database.migrations import run_migrations
from app.models.entities import (
    Document,
    DocumentChunk,
    Medication,
    SourceMetadata,
    User,
    new_uuid,
)
from app.preprocessing.chunker import (
    build_openfda_section_chunks,
    compose_openfda_raw_document_text,
)
from app.rag.embeddings import embedding_service

logger = logging.getLogger("medirag.seed")

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
CANDIDATE_DATASET_PATHS = [
    PROJECT_ROOT / "data" / "processed" / "openfda_medicines_200.json",
    BACKEND_DIR / "data" / "openfda_labels.json",
]


def _slugify_ascii(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9]+", "_", norm).strip("_") or "Medicament"


def _load_french_notices() -> List[Dict[str, Any]]:
    for path in CANDIDATE_DATASET_PATHS:
        if path.is_file():
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, list) and payload:
                return payload
    logger.warning("Aucun fichier de notices trouvé parmi %s", CANDIDATE_DATASET_PATHS)
    return []


def seed_initial_data(db: Session) -> None:
    """Indexe en lot (<2s) les 64 notices françaises claires et crée les comptes de démonstration."""
    started = time.perf_counter()
    if db.bind is not None:
        run_migrations(db.bind)

    settings = get_settings()

    admin = db.query(User).filter(User.email == settings.INITIAL_ADMIN_EMAIL.lower()).first()
    if admin is None:
        admin = User(
            email=settings.INITIAL_ADMIN_EMAIL.lower(),
            hashed_password=hash_password(settings.INITIAL_ADMIN_PASSWORD),
            full_name="Administrateur MediGuide",
            role="admin",
            preferred_language="fr",
            is_active=True,
        )
        db.add(admin)
        db.flush()

    pharmacist_email = "pharmacist@pharmarag.ai"
    pharmacist = db.query(User).filter(User.email == pharmacist_email).first()
    if pharmacist is None:
        pharmacist = User(
            email=pharmacist_email,
            hashed_password=hash_password("PharmaDemo2026!"),
            full_name="Dr. Sarah Bennani, Pharmacienne",
            role="pharmacist",
            preferred_language="fr",
            is_active=True,
        )
        db.add(pharmacist)
        db.commit()
    else:
        db.commit()

    records = _load_french_notices()
    if not records:
        return

    existing_brands = {
        row[0].strip().lower()
        for row in db.query(Medication.brand_name).all()
        if row[0]
    }

    med_objs: List[Medication] = []
    doc_objs: List[Document] = []
    meta_objs: List[SourceMetadata] = []
    pending_chunks: List[tuple[str, str, Any]] = []

    for rec in records:
        brand = (rec.get("brand_name") or "").strip()
        if not brand or brand.lower() in existing_brands:
            continue

        generic = (rec.get("generic_name") or brand).strip()
        purpose = (rec.get("purpose") or "").strip()
        raw_ind = (rec.get("indications") or "").strip()
        combined_indications = f"{purpose}\n\n{raw_ind}".strip() if (purpose and purpose not in raw_ind) else (raw_ind or purpose)

        med_id = new_uuid()
        doc_id = new_uuid()
        set_id = rec.get("openfda_set_id")
        authority = rec.get("primary_source_authority") or "ANSM"
        lang = rec.get("language") or "fr"
        doc_title = f"Notice — {brand} ({generic})"

        med_objs.append(
            Medication(
                id=med_id,
                openfda_set_id=set_id,
                openfda_id=rec.get("openfda_id"),
                brand_name=brand[:255],
                generic_name=generic[:255],
                active_ingredients=rec.get("active_ingredients") or [generic],
                therapeutic_class=(rec.get("therapeutic_class") or "Médicament")[:255],
                dosage_forms=(rec.get("dosage_forms") or "Voie orale")[:255],
                purpose=purpose,
                indications=combined_indications,
                posology=rec.get("posology", ""),
                contraindications=rec.get("contraindications", ""),
                warnings_precautions=rec.get("warnings_precautions", ""),
                interactions=rec.get("interactions", ""),
                side_effects=rec.get("side_effects", ""),
                clinical_pharmacology=rec.get("clinical_pharmacology", purpose),
                pregnancy=rec.get("pregnancy", ""),
                overdosage=rec.get("overdosage", ""),
                product_identifiers=rec.get("product_identifiers") or {},
                source_url=rec.get("source_url"),
                image_url=rec.get("image_url"),
                retrieved_at=rec.get("retrieved_at", "2025-02-15"),
                primary_source_authority=authority,
                language=lang,
            )
        )

        section_chunks = build_openfda_section_chunks(
            parsed_record=rec,
            document_title=doc_title,
            kb_type="openfda",
            max_chunks_per_section=1,
            chunk_size=1100,
            compact_bulk=False,
        )

        doc_objs.append(
            Document(
                id=doc_id,
                filename=f"Notice_{_slugify_ascii(brand)}.txt",
                file_type="txt",
                title=doc_title[:512],
                kb_type="openfda",
                source_authority=authority,
                source_url=rec.get("source_url"),
                publication_date=rec.get("publication_date", "2025-02-15"),
                version=rec.get("version", "Notice 2025"),
                language=lang,
                status="indexed",
                chunk_count=len(section_chunks),
                raw_text=compose_openfda_raw_document_text(rec),
                extracted_metadata={
                    "brand_name": brand,
                    "generic_name": generic,
                    "active_ingredients": rec.get("active_ingredients") or [generic],
                    "original_language": lang,
                    "kb_type": "openfda",
                },
                medication_id=med_id,
                uploaded_by=admin.id,
            )
        )

        meta_objs.append(
            SourceMetadata(
                id=new_uuid(),
                document_id=doc_id,
                source_name="Notice officielle",
                source_url=rec.get("source_url"),
                original_language=lang,
                regulatory_jurisdiction="FR_MA",
                retrieval_metadata={"categorie": rec.get("therapeutic_class", "")},
            )
        )

        for s_chunk in section_chunks:
            pending_chunks.append((doc_id, med_id, s_chunk))

        existing_brands.add(brand.lower())

    if med_objs:
        vectors = embedding_service.embed_texts([item[2].contextualized_content for item in pending_chunks])
        chunk_objs = [
            DocumentChunk(
                id=new_uuid(),
                document_id=doc_id,
                medication_id=med_id,
                chunk_index=s_chunk.chunk_index,
                section_title=s_chunk.section_title,
                page_number=s_chunk.page_number,
                content=s_chunk.content,
                contextualized_content=s_chunk.contextualized_content,
                embedding=vec,
                metadata_json=s_chunk.metadata,
            )
            for (doc_id, med_id, s_chunk), vec in zip(pending_chunks, vectors)
        ]

        db.bulk_save_objects(med_objs)
        db.bulk_save_objects(doc_objs)
        db.bulk_save_objects(meta_objs)
        db.bulk_save_objects(chunk_objs)
        db.commit()
        cache_service.invalidate_prefix("pharmarag:rag:")
        logger.info(
            "Indexé %d notices de médicaments en français (%d extraits) en %.2fs.",
            len(med_objs),
            len(chunk_objs),
            time.perf_counter() - started,
        )
