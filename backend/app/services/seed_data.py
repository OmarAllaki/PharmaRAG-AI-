"""Fast batch bootstrap of 200+ official US OpenFDA drug notices and MediRAG default accounts."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import time
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.migrations import run_migrations
from app.ingestion.openfda_client import ingest_openfda_records
from app.models.entities import User

logger = logging.getLogger("medirag.seed")

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
CANDIDATE_DATASET_PATHS = [
    PROJECT_ROOT / "data" / "processed" / "openfda_medicines_200.json",
    BACKEND_DIR / "data" / "openfda_labels.json",
]


def _load_openfda_seed_labels() -> List[Dict[str, Any]]:
    for path in CANDIDATE_DATASET_PATHS:
        if path.is_file():
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, list) and payload:
                return payload
    logger.warning("No OpenFDA seed dataset found in %s", CANDIDATE_DATASET_PATHS)
    return []


def seed_initial_data(db: Session) -> None:
    """Idempotent sub-3-second bootstrap of MediRAG accounts and 200+ official US OpenFDA medicines."""
    started = time.perf_counter()
    if db.bind is not None:
        run_migrations(db.bind)

    settings = get_settings()

    admin = db.query(User).filter(User.email == settings.INITIAL_ADMIN_EMAIL.lower()).first()
    if admin is None:
        admin = User(
            email=settings.INITIAL_ADMIN_EMAIL.lower(),
            hashed_password=hash_password(settings.INITIAL_ADMIN_PASSWORD),
            full_name="Dr. Admin — MediRAG Platform Lead",
            role="admin",
            preferred_language="fr",
            is_active=True,
        )
        db.add(admin)
        db.flush()
        logger.info("Seeded default administrator account: %s", admin.email)

    pharmacist_email = "pharmacist@pharmarag.ai"
    pharmacist = db.query(User).filter(User.email == pharmacist_email).first()
    if pharmacist is None:
        pharmacist = User(
            email=pharmacist_email,
            hashed_password=hash_password("PharmaDemo2026!"),
            full_name="Dr. Sarah Bennani, PharmD",
            role="pharmacist",
            preferred_language="fr",
            is_active=True,
        )
        db.add(pharmacist)
        db.commit()
        logger.info("Seeded demo pharmacist account: %s", pharmacist_email)
    else:
        db.commit()

    records = _load_openfda_seed_labels()
    if not records:
        return

    summary = ingest_openfda_records(db=db, records=records, uploaded_by=admin.id)
    elapsed = time.perf_counter() - started
    if summary["indexed_count"] > 0:
        logger.info(
            "MediRAG batch-indexed %d US OpenFDA medicines (%d total) in %.2fs.",
            summary["indexed_count"],
            summary["total_openfda_medications"],
            elapsed,
        )
