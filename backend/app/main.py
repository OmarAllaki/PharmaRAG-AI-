"""PharmaRAG AI — FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator, Dict
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import admin, auth, chat, documents, medications
from app.core.cache import cache_service
from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.core.logging import configure_logging, register_exception_handlers
from app.services.seed_data import seed_initial_data

settings = get_settings()
logger = configure_logging(debug=settings.APP_DEBUG)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting %s (%s mode)...", settings.APP_NAME, settings.APP_ENV)
    init_db()
    with SessionLocal() as db:
        seed_initial_data(db)
    yield
    logger.info("Shutting down %s.", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Intelligent Medication & Pharmaceutical Knowledge Platform powered by "
        "Hybrid Retrieval-Augmented Generation (pgvector + BM25 + Cross-Encoder Reranking) "
        "and Clinical Medical Safety Guardrails."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(medications.router, prefix=settings.API_V1_PREFIX)
app.include_router(documents.router, prefix=settings.API_V1_PREFIX)
app.include_router(chat.router, prefix=settings.API_V1_PREFIX)
app.include_router(admin.router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["Health"])
def health_check() -> Dict[str, str]:
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "database_dialect": "postgresql+pgvector" if settings.is_postgres else "sqlite_local",
        "cache_backend": cache_service.backend_type,
    }
