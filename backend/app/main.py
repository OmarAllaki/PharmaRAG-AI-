"""MediRAG — AI Pharmaceutical Knowledge & OpenFDA RAG Platform Entrypoint."""

from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import admin, auth, chat, documents, evaluation, ingestion, medications, search
from app.core.cache import cache_service
from app.core.config import get_settings
from app.core.logging import configure_logging, register_exception_handlers
from app.database import SessionLocal, init_db
from app.embeddings.embedder import embedding_service
from app.generation.llm_generator import get_ollama_runtime_status
from app.reranking.bge_reranker import reranker_service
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
        "MediRAG — AI Pharmaceutical Assistant powered by Hybrid Retrieval-Augmented Generation "
        "(200+ Official US OpenFDA Drug Labels + Isolated PDF KB + BAAI/bge-m3 + pgvector + BM25 + "
        "BAAI/bge-reranker-v2-m3 + Ollama Llama 3), Automatic FR/EN/AR Detection, and Clinical Safety Guardrails."
    ),
    version="3.0.0",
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

# Mount all routers under BOTH /api (Section 12 clean paths) AND /api/v1 (backward-compatible paths)
for api_prefix in (settings.API_PREFIX, settings.API_V1_PREFIX):
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(medications.router, prefix=api_prefix)
    app.include_router(search.router, prefix=api_prefix)
    app.include_router(documents.router, prefix=api_prefix)
    app.include_router(chat.router, prefix=api_prefix)
    app.include_router(ingestion.router, prefix=api_prefix)
    app.include_router(evaluation.router, prefix=api_prefix)
    app.include_router(admin.router, prefix=api_prefix)


@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
def health_check() -> Dict[str, Any]:
    ollama_info = get_ollama_runtime_status()
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "database_dialect": "postgresql+pgvector" if settings.is_postgres else "sqlite_local",
        "cache_backend": cache_service.backend_type,
        "ollama_status": ollama_info["ollama_status"],
        "ollama_model": ollama_info["ollama_model"],
        "embedding_model": embedding_service.model_label,
        "reranker_model": reranker_service.model_label,
    }
