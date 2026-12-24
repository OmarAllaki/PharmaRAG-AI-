"""Modular SQLAlchemy session & migration bootstrap compatible with app.core.database."""

from app.core.database import Base, SessionLocal, engine, get_db, init_db as _core_init_db
from app.database.migrations import run_migrations


def init_db() -> None:
    """Create pgvector extension / tables and apply idempotent schema migrations."""
    _core_init_db()
    run_migrations(engine)


__all__ = ["Base", "SessionLocal", "engine", "get_db", "init_db", "run_migrations"]
