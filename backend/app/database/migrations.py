"""Idempotent schema migration runner for SQLite and PostgreSQL + pgvector."""

from __future__ import annotations

import logging
from typing import List, Tuple
from sqlalchemy import Engine, inspect, text
from app.core.database import Base

logger = logging.getLogger("medirag.migrations")

MEDICATION_NEW_COLUMNS: List[Tuple[str, str, str]] = [
    ("openfda_set_id", "VARCHAR(128)", "VARCHAR(128)"),
    ("openfda_id", "VARCHAR(128)", "VARCHAR(128)"),
    ("purpose", "TEXT DEFAULT ''", "TEXT DEFAULT ''"),
    ("clinical_pharmacology", "TEXT DEFAULT ''", "TEXT DEFAULT ''"),
    ("pregnancy", "TEXT DEFAULT ''", "TEXT DEFAULT ''"),
    ("overdosage", "TEXT DEFAULT ''", "TEXT DEFAULT ''"),
    ("product_identifiers", "JSON DEFAULT '{}'", "JSONB DEFAULT '{}'::jsonb"),
    ("source_url", "VARCHAR(512)", "VARCHAR(512)"),
    ("image_url", "VARCHAR(512)", "VARCHAR(512)"),
    ("retrieved_at", "VARCHAR(64)", "VARCHAR(64)"),
]

DOCUMENT_NEW_COLUMNS: List[Tuple[str, str, str]] = [
    ("kb_type", "VARCHAR(32) NOT NULL DEFAULT 'openfda'", "VARCHAR(32) NOT NULL DEFAULT 'openfda'"),
]


def run_migrations(target_engine: Engine) -> None:
    """Ensure all MediRAG tables and columns exist on existing or fresh SQLite / PostgreSQL databases."""
    is_pg = target_engine.dialect.name == "postgresql"
    if is_pg:
        with target_engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    from app.models import entities  # noqa: F401

    Base.metadata.create_all(bind=target_engine)

    inspector = inspect(target_engine)
    existing_tables = set(inspector.get_table_names())

    if "medications" in existing_tables:
        med_cols = {col["name"] for col in inspector.get_columns("medications")}
        with target_engine.begin() as conn:
            for col_name, sqlite_ddl, pg_ddl in MEDICATION_NEW_COLUMNS:
                if col_name not in med_cols:
                    ddl = pg_ddl if is_pg else sqlite_ddl
                    conn.execute(text(f"ALTER TABLE medications ADD COLUMN {col_name} {ddl}"))
                    logger.info("Migrated column medications.%s", col_name)

    if "documents" in existing_tables:
        doc_cols = {col["name"] for col in inspector.get_columns("documents")}
        with target_engine.begin() as conn:
            for col_name, sqlite_ddl, pg_ddl in DOCUMENT_NEW_COLUMNS:
                if col_name not in doc_cols:
                    ddl = pg_ddl if is_pg else sqlite_ddl
                    conn.execute(text(f"ALTER TABLE documents ADD COLUMN {col_name} {ddl}"))
                    logger.info("Migrated column documents.%s", col_name)
