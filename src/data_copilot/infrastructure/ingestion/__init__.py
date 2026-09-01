"""Dataset ingestion adapters."""

from data_copilot.infrastructure.ingestion.pipeline import (
    DatasetIngestionResult,
    SourceIngestionResult,
    ingest_dataset,
)

__all__ = ["DatasetIngestionResult", "SourceIngestionResult", "ingest_dataset"]
