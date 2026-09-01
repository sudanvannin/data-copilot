"""Integration tests for DuckDB views, metrics, and reference queries."""

from collections import defaultdict
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from data_copilot.domain.analytics import ReviewMetricFilters
from data_copilot.infrastructure.database import DuckDbAnalyticsDatabase
from data_copilot.infrastructure.database.validation import validate_analytics_database
from data_copilot.infrastructure.ingestion.records import (
    build_product_record,
    build_review_record,
)
from data_copilot.infrastructure.ingestion.schemas import PRODUCT_SCHEMA, REVIEW_SCHEMA


def test_reconciles_deduplicated_views_metrics_and_reference_queries(
    tmp_path: Path,
) -> None:
    _write_analytical_fixture(tmp_path)

    with DuckDbAnalyticsDatabase(tmp_path) as analytics_database:
        validation_report = validate_analytics_database(analytics_database)
        review_metrics = analytics_database.calculate_review_metrics()
        product_metrics = analytics_database.calculate_product_metrics()
        product_reference = analytics_database.execute_reference_query("top_product_performance")
        authorized_relation_names = analytics_database.list_authorized_relations()

    assert validation_report.source_review_count == 6
    assert validation_report.analytical_review_count == 5
    assert validation_report.duplicate_review_count == 1
    assert validation_report.distinct_review_id_count == 5
    assert validation_report.monthly_review_count == 5
    assert validation_report.unmatched_review_count == 1
    assert review_metrics.review_count == 5
    assert review_metrics.unique_reviewer_count == 5
    assert review_metrics.average_rating == 3.0
    assert review_metrics.negative_review_count == 2
    assert review_metrics.negative_review_rate == 0.4
    assert review_metrics.positive_review_count == 2
    assert review_metrics.positive_review_rate == 0.4
    assert review_metrics.verified_purchase_count == 4
    assert review_metrics.verified_purchase_rate == 0.8
    assert review_metrics.helpful_vote_count == 2
    assert product_metrics.product_count == 2
    assert product_metrics.priced_product_count == 2
    assert product_metrics.average_product_price == 20.0
    assert product_reference.rows
    assert "semantic_products" in authorized_relation_names
    assert (
        dict(validation_report.reference_query_row_counts)["official_review_metric_snapshot"] == 1
    )


def test_applies_year_and_product_filters_to_official_metrics(tmp_path: Path) -> None:
    _write_analytical_fixture(tmp_path)

    with DuckDbAnalyticsDatabase(tmp_path) as analytics_database:
        review_metrics = analytics_database.calculate_review_metrics(
            ReviewMetricFilters(
                minimum_review_year=2023,
                maximum_review_year=2023,
                parent_asin="PRODUCT-1",
            )
        )

    assert review_metrics.review_count == 2
    assert review_metrics.average_rating == 4.5
    assert review_metrics.helpful_vote_count == 2


def test_rejects_unknown_reference_query_name(tmp_path: Path) -> None:
    _write_analytical_fixture(tmp_path)

    with (
        DuckDbAnalyticsDatabase(tmp_path) as analytics_database,
        pytest.raises(KeyError),
    ):
        analytics_database.execute_reference_query("unapproved_query")


def test_rejects_open_when_parquet_datasets_are_missing(tmp_path: Path) -> None:
    analytics_database = DuckDbAnalyticsDatabase(tmp_path)

    with pytest.raises(FileNotFoundError, match="review Parquet"):
        analytics_database.open()


def _write_analytical_fixture(project_root: Path) -> None:
    review_records: list[dict[str, object]] = []
    for rating in range(1, 6):
        parent_asin = "PRODUCT-1" if rating in (4, 5) else "PRODUCT-2"
        if rating == 3:
            parent_asin = "MISSING-PRODUCT"
        review_records.append(
            build_review_record(
                {
                    "rating": float(rating),
                    "title": f"Rating {rating}",
                    "text": f"Review with rating {rating}.",
                    "asin": f"VARIANT-{rating}",
                    "parent_asin": parent_asin,
                    "user_id": f"USER-{rating}",
                    "timestamp": (1_690_000_000_000 if rating >= 4 else 1_650_000_000_000),
                    "helpful_vote": 0,
                    "verified_purchase": rating != 3,
                }
            )
        )

    duplicate_review_source: dict[str, object] = {
        "rating": 5.0,
        "title": "Rating 5",
        "text": "Review with rating 5.",
        "asin": "VARIANT-5",
        "parent_asin": "PRODUCT-1",
        "user_id": "USER-5",
        "timestamp": 1_690_000_000_000,
        "helpful_vote": 2,
        "verified_purchase": True,
    }
    review_records.append(build_review_record(duplicate_review_source))

    records_by_year: dict[int, list[dict[str, object]]] = defaultdict(list)
    for review_record in review_records:
        review_year = review_record["review_year"]
        assert isinstance(review_year, int)
        records_by_year[review_year].append(review_record)
    for review_year, year_records in records_by_year.items():
        review_file_path = (
            project_root
            / "data"
            / "processed"
            / "reviews"
            / f"review_year={review_year}"
            / "part-00000.parquet"
        )
        review_file_path.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(
            pa.Table.from_pylist(year_records, schema=REVIEW_SCHEMA),
            review_file_path,
        )

    product_records = [
        build_product_record(
            {
                "parent_asin": "PRODUCT-1",
                "title": "First Product",
                "price": 10.0,
                "rating_number": 2,
            }
        ),
        build_product_record(
            {
                "parent_asin": "PRODUCT-2",
                "title": "Second Product",
                "price": 30.0,
                "rating_number": 2,
            }
        ),
    ]
    product_file_path = project_root / "data" / "processed" / "products" / "part-00000.parquet"
    product_file_path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(
        pa.Table.from_pylist(product_records, schema=PRODUCT_SCHEMA),
        product_file_path,
    )
