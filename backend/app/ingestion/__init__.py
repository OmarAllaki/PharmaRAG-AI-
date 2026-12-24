"""Pharmaceutical ingestion package: OpenFDA API client, DailyMed/RxNorm adapter, and isolated PDF ingestor."""

from app.ingestion.dailymed_adapter import DailyMedAdapter, RxNormNormalizer, dailymed_adapter
from app.ingestion.openfda_client import (
    OPENFDA_LABEL_API_URL,
    OpenFDAClient,
    ingest_openfda_records,
    openfda_client,
    parse_openfda_record,
    sync_openfda_to_db,
)
from app.ingestion.pdf_ingestor import ingest_uploaded_pdf_document

__all__ = [
    "DailyMedAdapter",
    "OPENFDA_LABEL_API_URL",
    "OpenFDAClient",
    "RxNormNormalizer",
    "dailymed_adapter",
    "ingest_openfda_records",
    "ingest_uploaded_pdf_document",
    "openfda_client",
    "parse_openfda_record",
    "sync_openfda_to_db",
]
