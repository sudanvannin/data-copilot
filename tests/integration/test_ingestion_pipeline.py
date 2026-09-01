"""Integration tests for streaming gzip ingestion and reconciliation."""

import gzip
import json
from pathlib import Path

import pyarrow.parquet as pq

from data_copilot.infrastructure.ingestion import ingest_dataset
from data_copilot.infrastructure.observability import configure_structured_logging


def test_ingests_valid_rows_and_quarantines_invalid_rows(tmp_path: Path) -> None:
    source_directory = tmp_path / "data" / "raw"
    source_directory.mkdir(parents=True)
    _write_jsonl_gzip(
        source_directory / "Video_Games.jsonl.gz",
        (
            {
                "rating": 5.0,
                "title": "Excellent",
                "text": "Works well.",
                "asin": "VARIANT-1",
                "parent_asin": "PRODUCT-1",
                "user_id": "USER-1",
                "timestamp": 1_690_000_000_000,
                "helpful_vote": 1,
                "verified_purchase": True,
            },
            {
                "rating": 9.0,
                "asin": "VARIANT-2",
                "parent_asin": "PRODUCT-2",
                "user_id": "USER-2",
                "timestamp": 1_690_000_000_000,
            },
        ),
    )
    _write_jsonl_gzip(
        source_directory / "meta_Video_Games.jsonl.gz",
        (
            {
                "parent_asin": "PRODUCT-1",
                "title": "Space Game",
                "main_category": "Video Games",
                "rating_number": 10,
                "description": ["Explore the galaxy"],
                "features": ["Single player"],
                "categories": ["Video Games", "PC"],
            },
        ),
    )
    configure_structured_logging("ERROR")

    ingestion_result = ingest_dataset(
        tmp_path,
        batch_row_count=1,
        maximum_storage_bytes=100_000_000,
    )

    review_file_path = (
        tmp_path / "data" / "processed" / "reviews" / "review_year=2023" / "part-00000.parquet"
    )
    product_file_path = tmp_path / "data" / "processed" / "products" / "part-00000.parquet"
    quarantine_file_path = tmp_path / "data" / "quarantine" / "reviews" / "part-00000.parquet"
    manifest_path = tmp_path / "data" / "manifests" / "ingestion_manifest.json"
    manifest_payload = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert pq.read_metadata(review_file_path).num_rows == 1
    assert pq.read_metadata(product_file_path).num_rows == 1
    assert pq.read_metadata(quarantine_file_path).num_rows == 1
    assert ingestion_result.sources[0].read_count == 2
    assert ingestion_result.sources[0].accepted_count == 1
    assert ingestion_result.sources[0].rejected_count == 1
    assert manifest_payload["status"] == "completed"
    assert manifest_payload["sources"][0]["read_count"] == 2
    assert not list((tmp_path / "data").rglob("*.part"))
    assert not list((tmp_path / "data").rglob("*.jsonl"))


def _write_jsonl_gzip(
    source_file_path: Path,
    source_records: tuple[dict[str, object], ...],
) -> None:
    with gzip.open(source_file_path, "wt", encoding="utf-8") as source_file:
        for source_record in source_records:
            source_file.write(json.dumps(source_record))
            source_file.write("\n")
