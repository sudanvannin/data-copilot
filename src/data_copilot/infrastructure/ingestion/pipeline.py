"""Streaming gzip-to-Parquet ingestion pipeline for Amazon Reviews 2023."""

from __future__ import annotations

import gzip
import json
import os
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import pyarrow as pa
import pyarrow.parquet as pq
from structlog.typing import FilteringBoundLogger

from data_copilot.domain.exceptions import StorageBudgetExceededError
from data_copilot.infrastructure.ingestion.records import (
    SourceRecordValidationError,
    build_product_record,
    build_quarantine_record,
    build_review_record,
    parse_json_object,
)
from data_copilot.infrastructure.ingestion.schemas import (
    PIPELINE_VERSION,
    PRODUCT_SCHEMA,
    QUARANTINE_SCHEMA,
    REVIEW_SCHEMA,
)
from data_copilot.infrastructure.observability import get_structured_logger

DEFAULT_BATCH_ROW_COUNT: Final[int] = 25_000
REVIEW_SOURCE_FILE_NAME: Final[str] = "Video_Games.jsonl.gz"
PRODUCT_SOURCE_FILE_NAME: Final[str] = "meta_Video_Games.jsonl.gz"
INGESTION_MANIFEST_FILE_NAME: Final[str] = "ingestion_manifest.json"
PARQUET_FILE_NAME: Final[str] = "part-00000.parquet"
PARQUET_COMPRESSION: Final[str] = "zstd"

CanonicalRecord = dict[str, object]
CanonicalRecordBuilder = Callable[[Mapping[str, object]], CanonicalRecord]
BatchWriter = Callable[[Sequence[CanonicalRecord]], None]


@dataclass(frozen=True, slots=True)
class SourceIngestionResult:
    """Summarize one reconciled source ingestion."""

    source_file: str
    source_size_bytes: int
    read_count: int
    accepted_count: int
    rejected_count: int
    schema_fields: tuple[str, ...]
    output_files: tuple[str, ...]
    quarantine_file: str | None


@dataclass(frozen=True, slots=True)
class DatasetIngestionResult:
    """Summarize the completed Phase 3 pipeline."""

    pipeline_version: str
    started_at: str
    completed_at: str
    manifest_path: str
    sources: tuple[SourceIngestionResult, ...]


@dataclass(frozen=True, slots=True)
class _StreamCounts:
    read_count: int
    accepted_count: int
    rejected_count: int
    quarantine_file_path: Path | None


@dataclass(frozen=True, slots=True)
class _IngestionContext:
    project_root: Path
    data_directory: Path
    processed_directory: Path
    quarantine_directory: Path
    batch_row_count: int
    maximum_storage_bytes: int
    ingestion_logger: FilteringBoundLogger


class IncrementalParquetWriter:
    """Write bounded batches to a temporary Parquet file before publication."""

    def __init__(self, final_file_path: Path, parquet_schema: pa.Schema) -> None:
        self._final_file_path = final_file_path
        self._partial_file_path = final_file_path.with_suffix(".parquet.part")
        self._parquet_schema = parquet_schema
        self._parquet_writer: pq.ParquetWriter | None = None
        self._is_closed = False

    @property
    def final_file_path(self) -> Path:
        """Return the path that becomes visible after successful publication."""
        return self._final_file_path

    @property
    def has_records(self) -> bool:
        """Return whether at least one batch opened the writer."""
        return self._parquet_writer is not None

    def write_records(self, records: Sequence[CanonicalRecord]) -> None:
        """Append one bounded record batch.

        Args:
            records: Canonical records matching the configured Arrow schema.

        Raises:
            RuntimeError: When called after the writer has been closed.
        """
        if self._is_closed:
            raise RuntimeError("Cannot write records after the Parquet writer is closed.")
        if not records:
            return

        if self._parquet_writer is None:
            self._partial_file_path.parent.mkdir(parents=True, exist_ok=True)
            self._parquet_writer = pq.ParquetWriter(
                self._partial_file_path,
                self._parquet_schema,
                compression=PARQUET_COMPRESSION,
                write_statistics=True,
            )

        record_table = pa.Table.from_pylist(list(records), schema=self._parquet_schema)
        self._parquet_writer.write_table(record_table)

    def close(self) -> None:
        """Close the underlying writer without publishing its temporary file."""
        if self._is_closed:
            return
        if self._parquet_writer is not None:
            self._parquet_writer.close()
        self._is_closed = True

    def publish(self) -> Path | None:
        """Atomically expose a closed Parquet file.

        Returns:
            The final path, or ``None`` when no records were written.

        Raises:
            RuntimeError: When called before closing the writer.
        """
        if not self._is_closed:
            raise RuntimeError("The Parquet writer must be closed before publication.")
        if self._parquet_writer is None:
            return None
        self._partial_file_path.replace(self._final_file_path)
        return self._final_file_path


def ingest_dataset(
    project_root: Path,
    *,
    batch_row_count: int = DEFAULT_BATCH_ROW_COUNT,
    maximum_storage_bytes: int,
) -> DatasetIngestionResult:
    """Ingest both Phase 3 source files into reconciled Parquet datasets.

    Args:
        project_root: Repository root containing the managed ``data`` directory.
        batch_row_count: Maximum number of accepted records retained before a flush.
        maximum_storage_bytes: Hard limit for all project-managed data.

    Returns:
        Reconciled source counts and the completed manifest path.

    Raises:
        FileNotFoundError: When either required source gzip is absent.
        StorageBudgetExceededError: When managed data exceeds the configured limit.
        ValueError: When a numeric argument is not positive.
    """
    if batch_row_count <= 0:
        raise ValueError("batch_row_count must be greater than zero.")
    if maximum_storage_bytes <= 0:
        raise ValueError("maximum_storage_bytes must be greater than zero.")

    resolved_project_root = project_root.resolve()
    data_directory = resolved_project_root / "data"
    source_directory = data_directory / "raw"
    processed_directory = data_directory / "processed"
    quarantine_directory = data_directory / "quarantine"
    manifest_path = data_directory / "manifests" / INGESTION_MANIFEST_FILE_NAME
    review_source_path = source_directory / REVIEW_SOURCE_FILE_NAME
    product_source_path = source_directory / PRODUCT_SOURCE_FILE_NAME
    _require_source_file(review_source_path)
    _require_source_file(product_source_path)
    _validate_storage_budget(data_directory, maximum_storage_bytes)

    started_at = datetime.now(UTC)
    ingestion_logger = get_structured_logger(__name__)
    ingestion_logger.info(
        "ingestion_started",
        pipeline_version=PIPELINE_VERSION,
        batch_row_count=batch_row_count,
    )

    ingestion_context = _IngestionContext(
        project_root=resolved_project_root,
        data_directory=data_directory,
        processed_directory=processed_directory,
        quarantine_directory=quarantine_directory,
        batch_row_count=batch_row_count,
        maximum_storage_bytes=maximum_storage_bytes,
        ingestion_logger=ingestion_logger,
    )

    review_result = _ingest_reviews(
        ingestion_context=ingestion_context,
        source_file_path=review_source_path,
    )
    product_result = _ingest_products(
        ingestion_context=ingestion_context,
        source_file_path=product_source_path,
    )

    completed_at = datetime.now(UTC)
    source_results = (review_result, product_result)
    _write_ingestion_manifest(
        manifest_path=manifest_path,
        started_at=started_at,
        completed_at=completed_at,
        source_results=source_results,
    )
    _validate_storage_budget(data_directory, maximum_storage_bytes)
    ingestion_logger.info(
        "ingestion_completed",
        review_count=review_result.accepted_count,
        product_count=product_result.accepted_count,
        rejected_count=sum(result.rejected_count for result in source_results),
        manifest_path=str(manifest_path),
    )

    return DatasetIngestionResult(
        pipeline_version=PIPELINE_VERSION,
        started_at=started_at.isoformat(),
        completed_at=completed_at.isoformat(),
        manifest_path=str(manifest_path),
        sources=source_results,
    )


def _ingest_reviews(
    ingestion_context: _IngestionContext,
    source_file_path: Path,
) -> SourceIngestionResult:
    review_writers_by_year: dict[int, IncrementalParquetWriter] = {}

    def write_review_batch(review_records: Sequence[CanonicalRecord]) -> None:
        records_by_year: dict[int, list[CanonicalRecord]] = defaultdict(list)
        for review_record in review_records:
            review_year = review_record["review_year"]
            if not isinstance(review_year, int):
                raise TypeError("review_year must be an integer after normalization.")
            records_by_year[review_year].append(review_record)

        for review_year, partition_records in records_by_year.items():
            review_writer = review_writers_by_year.get(review_year)
            if review_writer is None:
                review_writer = IncrementalParquetWriter(
                    ingestion_context.processed_directory
                    / "reviews"
                    / f"review_year={review_year}"
                    / PARQUET_FILE_NAME,
                    REVIEW_SCHEMA,
                )
                review_writers_by_year[review_year] = review_writer
            review_writer.write_records(partition_records)

    try:
        stream_counts = _stream_source_records(
            ingestion_context=ingestion_context,
            source_file_path=source_file_path,
            canonical_record_builder=build_review_record,
            batch_writer=write_review_batch,
            quarantine_file_path=(
                ingestion_context.quarantine_directory / "reviews" / PARQUET_FILE_NAME
            ),
        )
    except BaseException:
        _close_writers(tuple(review_writers_by_year.values()))
        raise

    ordered_review_writers = tuple(
        review_writers_by_year[review_year] for review_year in sorted(review_writers_by_year)
    )
    _close_writers(ordered_review_writers)
    output_file_paths = _publish_writers(ordered_review_writers)
    _reconcile_parquet_row_count(output_file_paths, stream_counts.accepted_count)
    _reconcile_quarantine_row_count(
        stream_counts.quarantine_file_path,
        stream_counts.rejected_count,
    )
    return _build_source_result(
        project_root=ingestion_context.project_root,
        source_file_path=source_file_path,
        stream_counts=stream_counts,
        parquet_schema=REVIEW_SCHEMA,
        output_file_paths=output_file_paths,
    )


def _ingest_products(
    ingestion_context: _IngestionContext,
    source_file_path: Path,
) -> SourceIngestionResult:
    product_writer = IncrementalParquetWriter(
        ingestion_context.processed_directory / "products" / PARQUET_FILE_NAME,
        PRODUCT_SCHEMA,
    )
    try:
        stream_counts = _stream_source_records(
            ingestion_context=ingestion_context,
            source_file_path=source_file_path,
            canonical_record_builder=build_product_record,
            batch_writer=product_writer.write_records,
            quarantine_file_path=(
                ingestion_context.quarantine_directory / "products" / PARQUET_FILE_NAME
            ),
        )
    except BaseException:
        product_writer.close()
        raise

    product_writer.close()
    published_product_file_path = product_writer.publish()
    output_file_paths = (
        (published_product_file_path,) if published_product_file_path is not None else ()
    )
    _reconcile_parquet_row_count(output_file_paths, stream_counts.accepted_count)
    _reconcile_quarantine_row_count(
        stream_counts.quarantine_file_path,
        stream_counts.rejected_count,
    )
    return _build_source_result(
        project_root=ingestion_context.project_root,
        source_file_path=source_file_path,
        stream_counts=stream_counts,
        parquet_schema=PRODUCT_SCHEMA,
        output_file_paths=output_file_paths,
    )


def _stream_source_records(
    ingestion_context: _IngestionContext,
    source_file_path: Path,
    canonical_record_builder: CanonicalRecordBuilder,
    batch_writer: BatchWriter,
    quarantine_file_path: Path,
) -> _StreamCounts:
    accepted_records: list[CanonicalRecord] = []
    quarantine_records: list[CanonicalRecord] = []
    quarantine_writer = IncrementalParquetWriter(
        quarantine_file_path,
        QUARANTINE_SCHEMA,
    )
    read_count = 0
    accepted_count = 0
    rejected_count = 0

    try:
        with gzip.open(source_file_path, "rt", encoding="utf-8") as source_file:
            for source_line_number, raw_record_text in enumerate(source_file, start=1):
                read_count += 1
                try:
                    source_record = parse_json_object(raw_record_text)
                    accepted_records.append(canonical_record_builder(source_record))
                    accepted_count += 1
                except SourceRecordValidationError as validation_error:
                    quarantine_records.append(
                        build_quarantine_record(
                            source_file_name=source_file_path.name,
                            source_line_number=source_line_number,
                            validation_error=validation_error,
                            raw_record_text=raw_record_text,
                        )
                    )
                    rejected_count += 1

                if len(accepted_records) >= ingestion_context.batch_row_count:
                    batch_writer(accepted_records)
                    accepted_records.clear()
                    _report_ingestion_progress(
                        source_file_path,
                        read_count,
                        accepted_count,
                        rejected_count,
                        ingestion_context.ingestion_logger,
                    )
                    _validate_storage_budget(
                        ingestion_context.data_directory,
                        ingestion_context.maximum_storage_bytes,
                    )
                if len(quarantine_records) >= ingestion_context.batch_row_count:
                    quarantine_writer.write_records(quarantine_records)
                    quarantine_records.clear()

        batch_writer(accepted_records)
        quarantine_writer.write_records(quarantine_records)
        accepted_records.clear()
        quarantine_records.clear()
        quarantine_writer.close()
        published_quarantine_file_path = quarantine_writer.publish()
    except BaseException:
        quarantine_writer.close()
        raise

    if read_count != accepted_count + rejected_count:
        message = (
            "Source count reconciliation failed: "
            f"read_count={read_count} accepted_count={accepted_count} "
            f"rejected_count={rejected_count}"
        )
        raise RuntimeError(message)

    _report_ingestion_progress(
        source_file_path,
        read_count,
        accepted_count,
        rejected_count,
        ingestion_context.ingestion_logger,
    )
    return _StreamCounts(
        read_count=read_count,
        accepted_count=accepted_count,
        rejected_count=rejected_count,
        quarantine_file_path=published_quarantine_file_path,
    )


def _build_source_result(
    project_root: Path,
    source_file_path: Path,
    stream_counts: _StreamCounts,
    parquet_schema: pa.Schema,
    output_file_paths: Sequence[Path],
) -> SourceIngestionResult:
    quarantine_file = (
        _relative_path_text(stream_counts.quarantine_file_path, project_root)
        if stream_counts.quarantine_file_path is not None
        else None
    )
    return SourceIngestionResult(
        source_file=_relative_path_text(source_file_path, project_root),
        source_size_bytes=source_file_path.stat().st_size,
        read_count=stream_counts.read_count,
        accepted_count=stream_counts.accepted_count,
        rejected_count=stream_counts.rejected_count,
        schema_fields=tuple(parquet_schema.names),
        output_files=tuple(
            _relative_path_text(output_file_path, project_root)
            for output_file_path in output_file_paths
        ),
        quarantine_file=quarantine_file,
    )


def _write_ingestion_manifest(
    manifest_path: Path,
    started_at: datetime,
    completed_at: datetime,
    source_results: Sequence[SourceIngestionResult],
) -> None:
    manifest_payload = {
        "pipeline_version": PIPELINE_VERSION,
        "status": "completed",
        "started_at": started_at.isoformat(),
        "completed_at": completed_at.isoformat(),
        "sources": [asdict(source_result) for source_result in source_results],
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    partial_manifest_path = manifest_path.with_suffix(".json.part")
    partial_manifest_path.write_text(
        json.dumps(manifest_payload, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    partial_manifest_path.replace(manifest_path)


def _reconcile_parquet_row_count(
    parquet_file_paths: Sequence[Path],
    expected_row_count: int,
) -> None:
    actual_row_count = sum(
        pq.read_metadata(parquet_file_path).num_rows for parquet_file_path in parquet_file_paths
    )
    if actual_row_count != expected_row_count:
        message = (
            "Parquet count reconciliation failed: "
            f"expected_row_count={expected_row_count} actual_row_count={actual_row_count}"
        )
        raise RuntimeError(message)


def _reconcile_quarantine_row_count(
    quarantine_file_path: Path | None,
    expected_row_count: int,
) -> None:
    actual_row_count = (
        pq.read_metadata(quarantine_file_path).num_rows if quarantine_file_path is not None else 0
    )
    if actual_row_count != expected_row_count:
        message = (
            "Quarantine count reconciliation failed: "
            f"expected_row_count={expected_row_count} actual_row_count={actual_row_count}"
        )
        raise RuntimeError(message)


def _close_writers(parquet_writers: Sequence[IncrementalParquetWriter]) -> None:
    for parquet_writer in parquet_writers:
        parquet_writer.close()


def _publish_writers(
    parquet_writers: Sequence[IncrementalParquetWriter],
) -> tuple[Path, ...]:
    published_file_paths: list[Path] = []
    for parquet_writer in parquet_writers:
        published_file_path = parquet_writer.publish()
        if published_file_path is not None:
            published_file_paths.append(published_file_path)
    return tuple(published_file_paths)


def _report_ingestion_progress(
    source_file_path: Path,
    read_count: int,
    accepted_count: int,
    rejected_count: int,
    ingestion_logger: FilteringBoundLogger,
) -> None:
    ingestion_logger.info(
        "ingestion_progress",
        source_file=source_file_path.name,
        read_count=read_count,
        accepted_count=accepted_count,
        rejected_count=rejected_count,
    )


def _validate_storage_budget(data_directory: Path, maximum_storage_bytes: int) -> None:
    managed_storage_bytes = _calculate_directory_size_bytes(data_directory)
    if managed_storage_bytes > maximum_storage_bytes:
        message = (
            "Ingestion exceeded managed storage budget: "
            f"managed_storage_bytes={managed_storage_bytes} "
            f"maximum_storage_bytes={maximum_storage_bytes}"
        )
        raise StorageBudgetExceededError(message)


def _calculate_directory_size_bytes(directory_path: Path) -> int:
    total_size_bytes = 0
    pending_directory_paths = [directory_path]
    while pending_directory_paths:
        current_directory_path = pending_directory_paths.pop()
        with os.scandir(current_directory_path) as directory_entries:
            for directory_entry in directory_entries:
                if directory_entry.is_symlink():
                    continue
                if directory_entry.is_dir(follow_symlinks=False):
                    pending_directory_paths.append(Path(directory_entry.path))
                elif directory_entry.is_file(follow_symlinks=False):
                    total_size_bytes += directory_entry.stat(follow_symlinks=False).st_size
    return total_size_bytes


def _require_source_file(source_file_path: Path) -> None:
    if not source_file_path.is_file():
        raise FileNotFoundError(source_file_path)


def _relative_path_text(file_path: Path, project_root: Path) -> str:
    return file_path.resolve().relative_to(project_root).as_posix()
