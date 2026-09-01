"""Cross-query validation for the complete DuckDB analytical layer."""

from __future__ import annotations

import math
import time
from typing import Final

from data_copilot.domain.analytics import (
    AnalyticsRelationCounts,
    AnalyticsValidationReport,
    ProductMetrics,
    QueryTiming,
    ReferenceQueryResult,
    ReviewMetrics,
)
from data_copilot.infrastructure.database.analytics import DuckDbAnalyticsDatabase
from data_copilot.infrastructure.database.reference_queries import REFERENCE_QUERIES

EXPECTED_RATING_COUNT: Final[int] = 5


def validate_analytics_database(
    analytics_database: DuckDbAnalyticsDatabase,
) -> AnalyticsValidationReport:
    """Reconcile views, metrics, and approved reference queries.

    Args:
        analytics_database: An open analytical database over canonical Parquet files.

    Returns:
        Counts and timings after every invariant succeeds.

    Raises:
        RuntimeError: When any analytical invariant is violated.
    """
    query_timings: list[QueryTiming] = []

    started_at = time.perf_counter()
    relation_counts = analytics_database.calculate_validation_counts()
    query_timings.append(
        QueryTiming(
            query_name="relation_reconciliation",
            duration_seconds=time.perf_counter() - started_at,
        )
    )

    started_at = time.perf_counter()
    review_metrics = analytics_database.calculate_review_metrics()
    query_timings.append(
        QueryTiming(
            query_name="official_review_metrics",
            duration_seconds=time.perf_counter() - started_at,
        )
    )

    started_at = time.perf_counter()
    product_metrics = analytics_database.calculate_product_metrics()
    query_timings.append(
        QueryTiming(
            query_name="official_product_metrics",
            duration_seconds=time.perf_counter() - started_at,
        )
    )

    reference_query_results: dict[str, ReferenceQueryResult] = {}
    for query_name in REFERENCE_QUERIES:
        started_at = time.perf_counter()
        query_result = analytics_database.execute_reference_query(query_name)
        query_timings.append(
            QueryTiming(
                query_name=query_name,
                duration_seconds=time.perf_counter() - started_at,
            )
        )
        reference_query_results[query_name] = query_result

    _validate_relation_counts(relation_counts)
    if review_metrics.review_count != relation_counts.analytical_review_count:
        raise RuntimeError("Official review metrics do not match analytics_reviews.")
    if product_metrics.product_count != relation_counts.product_count:
        raise RuntimeError("Official product metrics do not match analytics_products.")
    _validate_reference_query_results(
        reference_query_results,
        review_metrics,
        product_metrics,
    )
    reference_query_row_counts = tuple(
        (query_name, len(query_result.rows))
        for query_name, query_result in reference_query_results.items()
    )

    return AnalyticsValidationReport(
        authorized_relation_names=analytics_database.list_authorized_relations(),
        source_review_count=relation_counts.source_review_count,
        analytical_review_count=relation_counts.analytical_review_count,
        duplicate_review_count=(
            relation_counts.source_review_count - relation_counts.analytical_review_count
        ),
        distinct_review_id_count=relation_counts.distinct_review_id_count,
        product_count=relation_counts.product_count,
        distinct_product_count=relation_counts.distinct_product_count,
        unmatched_review_count=relation_counts.unmatched_review_count,
        monthly_review_count=relation_counts.monthly_review_count,
        review_metrics=review_metrics,
        product_metrics=product_metrics,
        reference_query_row_counts=reference_query_row_counts,
        query_timings=tuple(query_timings),
    )


def _validate_relation_counts(relation_counts: AnalyticsRelationCounts) -> None:
    if relation_counts.source_review_count < relation_counts.analytical_review_count:
        raise RuntimeError("Analytical reviews exceed source review rows.")
    if relation_counts.analytical_review_count != relation_counts.distinct_review_id_count:
        raise RuntimeError("analytics_reviews contains duplicate review_id values.")
    if relation_counts.product_count != relation_counts.distinct_product_count:
        raise RuntimeError("analytics_products contains duplicate parent_asin values.")
    if relation_counts.monthly_review_count != relation_counts.analytical_review_count:
        raise RuntimeError("Monthly review metrics do not reconcile with analytics_reviews.")


def _validate_reference_query_results(
    reference_query_results: dict[str, ReferenceQueryResult],
    review_metrics: ReviewMetrics,
    product_metrics: ProductMetrics,
) -> None:
    rating_distribution = reference_query_results["rating_distribution"]
    if len(rating_distribution.rows) != EXPECTED_RATING_COUNT:
        raise RuntimeError("Rating distribution must contain exactly five ratings.")
    for query_name, query_result in reference_query_results.items():
        if not query_result.rows:
            raise RuntimeError(f"Reference query returned no rows: {query_name}.")

    review_metric_snapshot = reference_query_results["official_review_metric_snapshot"]
    _validate_metric_snapshot(
        review_metric_snapshot,
        expected_column_names=(
            "review_count",
            "unique_reviewer_count",
            "average_rating",
            "negative_review_count",
            "negative_review_rate",
            "positive_review_count",
            "positive_review_rate",
            "verified_purchase_count",
            "verified_purchase_rate",
            "helpful_vote_count",
        ),
        expected_metric_values=(
            review_metrics.review_count,
            review_metrics.unique_reviewer_count,
            review_metrics.average_rating,
            review_metrics.negative_review_count,
            review_metrics.negative_review_rate,
            review_metrics.positive_review_count,
            review_metrics.positive_review_rate,
            review_metrics.verified_purchase_count,
            review_metrics.verified_purchase_rate,
            review_metrics.helpful_vote_count,
        ),
    )

    product_metric_snapshot = reference_query_results["product_price_coverage"]
    _validate_metric_snapshot(
        product_metric_snapshot,
        expected_column_names=(
            "product_count",
            "priced_product_count",
            "average_product_price",
            "minimum_product_price",
            "maximum_product_price",
        ),
        expected_metric_values=(
            product_metrics.product_count,
            product_metrics.priced_product_count,
            product_metrics.average_product_price,
        ),
        validated_metric_count=3,
    )


def _validate_metric_snapshot(
    query_result: ReferenceQueryResult,
    expected_column_names: tuple[str, ...],
    expected_metric_values: tuple[int | float | None, ...],
    validated_metric_count: int | None = None,
) -> None:
    metric_count = validated_metric_count or len(expected_metric_values)
    if query_result.column_names != expected_column_names:
        raise RuntimeError(f"Reference query columns changed: {query_result.query_name}.")
    if len(query_result.rows) != 1:
        raise RuntimeError(f"Metric snapshot must return one row: {query_result.query_name}.")

    actual_metric_values = query_result.rows[0][:metric_count]
    for actual_metric_value, expected_metric_value in zip(
        actual_metric_values,
        expected_metric_values,
        strict=True,
    ):
        if isinstance(expected_metric_value, float):
            if not isinstance(actual_metric_value, (int, float)) or not math.isclose(
                float(actual_metric_value),
                expected_metric_value,
                rel_tol=1e-12,
            ):
                raise RuntimeError(
                    f"Reference metric differs from official metric: {query_result.query_name}."
                )
        elif actual_metric_value != expected_metric_value:
            raise RuntimeError(
                f"Reference metric differs from official metric: {query_result.query_name}."
            )
