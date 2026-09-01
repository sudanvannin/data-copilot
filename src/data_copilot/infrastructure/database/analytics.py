"""DuckDB analytical views and official metric queries."""

from __future__ import annotations

from pathlib import Path
from typing import Final, cast

import duckdb

from data_copilot.domain.analytics import (
    AnalyticsRelationCounts,
    ProductMetrics,
    ReferenceQueryResult,
    ReviewMetricFilters,
    ReviewMetrics,
)
from data_copilot.infrastructure.database.reference_queries import REFERENCE_QUERIES

AUTHORIZED_RELATION_NAMES: Final[tuple[str, ...]] = (
    "analytics_reviews",
    "analytics_products",
    "analytics_product_performance",
    "analytics_monthly_review_metrics",
    "semantic_products",
    "semantic_reviews",
)


class DuckDbAnalyticsDatabase:
    """Manage one in-memory DuckDB catalog over local Parquet files."""

    def __init__(self, project_root: Path) -> None:
        self._project_root = project_root.resolve()
        self._connection: duckdb.DuckDBPyConnection | None = None

    def __enter__(self) -> DuckDbAnalyticsDatabase:
        self.open()
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: object | None,
    ) -> None:
        self.close()

    def open(self) -> None:
        """Open DuckDB and create all authorized views.

        Raises:
            RuntimeError: When the database is already open.
            FileNotFoundError: When required Parquet datasets are absent.
        """
        if self._connection is not None:
            raise RuntimeError("The analytical database is already open.")
        review_file_paths = tuple(
            sorted((self._project_root / "data" / "processed" / "reviews").rglob("*.parquet"))
        )
        product_file_paths = tuple(
            sorted((self._project_root / "data" / "processed" / "products").glob("*.parquet"))
        )
        if not review_file_paths:
            raise FileNotFoundError("No review Parquet files were found.")
        if not product_file_paths:
            raise FileNotFoundError("No product Parquet files were found.")

        review_glob_path = (
            self._project_root / "data" / "processed" / "reviews" / "**" / "*.parquet"
        ).as_posix()
        product_glob_path = (
            self._project_root / "data" / "processed" / "products" / "*.parquet"
        ).as_posix()
        self._connection = duckdb.connect(":memory:")
        self._connection.execute("SET TimeZone = 'UTC'")
        self._create_views(review_glob_path, product_glob_path)

    def close(self) -> None:
        """Close DuckDB and release its in-memory catalog."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def list_authorized_relations(self) -> tuple[str, ...]:
        """Return the stable allowlist intended for future query generation."""
        return AUTHORIZED_RELATION_NAMES

    def calculate_review_metrics(
        self,
        metric_filters: ReviewMetricFilters | None = None,
    ) -> ReviewMetrics:
        """Calculate all official review metrics in one scan.

        Args:
            metric_filters: Optional year range and product identifier filters.

        Returns:
            Metrics over the deduplicated ``analytics_reviews`` view.
        """
        connection = self._require_connection()
        filters = metric_filters or ReviewMetricFilters()
        where_clause, query_parameters = _build_review_filter_clause(filters)
        metric_row = connection.execute(
            f"""
                SELECT
                    COUNT(*)::BIGINT AS review_count,
                    COUNT(DISTINCT user_id)::BIGINT AS unique_reviewer_count,
                    AVG(rating)::DOUBLE AS average_rating,
                    COUNT(*) FILTER (WHERE is_negative_review)::BIGINT
                        AS negative_review_count,
                    AVG(is_negative_review::INTEGER)::DOUBLE AS negative_review_rate,
                    COUNT(*) FILTER (WHERE is_positive_review)::BIGINT
                        AS positive_review_count,
                    AVG(is_positive_review::INTEGER)::DOUBLE AS positive_review_rate,
                    COUNT(*) FILTER (WHERE verified_purchase)::BIGINT
                        AS verified_purchase_count,
                    AVG(verified_purchase::INTEGER)::DOUBLE AS verified_purchase_rate,
                    COALESCE(SUM(helpful_vote_count), 0)::BIGINT AS helpful_vote_count
                FROM analytics_reviews
                {where_clause}
            """,
            query_parameters,
        ).fetchone()
        if metric_row is None:
            raise RuntimeError("DuckDB did not return the review metric row.")
        return ReviewMetrics(
            review_count=int(metric_row[0]),
            unique_reviewer_count=int(metric_row[1]),
            average_rating=_optional_float(metric_row[2]),
            negative_review_count=int(metric_row[3]),
            negative_review_rate=_optional_float(metric_row[4]),
            positive_review_count=int(metric_row[5]),
            positive_review_rate=_optional_float(metric_row[6]),
            verified_purchase_count=int(metric_row[7]),
            verified_purchase_rate=_optional_float(metric_row[8]),
            helpful_vote_count=int(metric_row[9]),
        )

    def calculate_product_metrics(self) -> ProductMetrics:
        """Calculate official product price metrics.

        Returns:
            Counts and average price over ``analytics_products``.
        """
        metric_row = (
            self._require_connection()
            .execute(
                """
                SELECT
                    COUNT(*)::BIGINT AS product_count,
                    COUNT(price_amount)::BIGINT AS priced_product_count,
                    AVG(price_amount)::DOUBLE AS average_product_price
                FROM analytics_products
            """
            )
            .fetchone()
        )
        if metric_row is None:
            raise RuntimeError("DuckDB did not return the product metric row.")
        return ProductMetrics(
            product_count=int(metric_row[0]),
            priced_product_count=int(metric_row[1]),
            average_product_price=_optional_float(metric_row[2]),
        )

    def execute_reference_query(self, query_name: str) -> ReferenceQueryResult:
        """Execute one approved and bounded reference query.

        Args:
            query_name: Key present in ``REFERENCE_QUERIES``.

        Returns:
            Column names and immutable result rows.

        Raises:
            KeyError: When the query name is not approved.
        """
        reference_sql = REFERENCE_QUERIES.get(query_name)
        if reference_sql is None:
            raise KeyError(query_name)
        query_cursor = self._require_connection().execute(reference_sql)
        column_names = tuple(column[0] for column in query_cursor.description)
        result_rows = cast("list[tuple[object, ...]]", query_cursor.fetchall())
        return ReferenceQueryResult(
            query_name=query_name,
            column_names=column_names,
            rows=tuple(result_rows),
        )

    def calculate_validation_counts(self) -> AnalyticsRelationCounts:
        """Calculate fixed reconciliation counts for all analytical relations.

        Returns:
            Source, deduplicated, product, relationship, and monthly counts.
        """
        count_row = (
            self._require_connection()
            .execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM _source_reviews)::BIGINT,
                    (SELECT COUNT(*) FROM analytics_reviews)::BIGINT,
                    (
                        SELECT COUNT(DISTINCT review_id)
                        FROM analytics_reviews
                    )::BIGINT,
                    (SELECT COUNT(*) FROM analytics_products)::BIGINT,
                    (
                        SELECT COUNT(DISTINCT parent_asin)
                        FROM analytics_products
                    )::BIGINT,
                    (
                        SELECT COUNT(*)
                        FROM analytics_reviews AS reviews
                        WHERE NOT EXISTS (
                            SELECT 1
                            FROM analytics_products AS products
                            WHERE products.parent_asin = reviews.parent_asin
                        )
                    )::BIGINT,
                    (
                        SELECT COALESCE(SUM(review_count), 0)
                        FROM analytics_monthly_review_metrics
                    )::BIGINT
            """
            )
            .fetchone()
        )
        if count_row is None:
            raise RuntimeError("DuckDB did not return analytical validation counts.")
        return AnalyticsRelationCounts(
            source_review_count=int(count_row[0]),
            analytical_review_count=int(count_row[1]),
            distinct_review_id_count=int(count_row[2]),
            product_count=int(count_row[3]),
            distinct_product_count=int(count_row[4]),
            unmatched_review_count=int(count_row[5]),
            monthly_review_count=int(count_row[6]),
        )

    def _create_views(self, review_glob_path: str, product_glob_path: str) -> None:
        connection = self._require_connection()
        escaped_review_glob_path = _escape_sql_literal(review_glob_path)
        escaped_product_glob_path = _escape_sql_literal(product_glob_path)
        connection.execute(
            f"""
                CREATE TEMP VIEW _source_reviews AS
                SELECT *
                FROM read_parquet(
                    '{escaped_review_glob_path}',
                    hive_partitioning = true
                );

                CREATE TEMP VIEW analytics_reviews AS
                SELECT *
                FROM _source_reviews
                QUALIFY ROW_NUMBER() OVER (
                    PARTITION BY review_id
                    ORDER BY
                        helpful_vote_count DESC,
                        review_timestamp DESC,
                        parent_asin,
                        asin
                ) = 1;

                CREATE TEMP VIEW analytics_products AS
                SELECT *
                FROM read_parquet('{escaped_product_glob_path}');

                CREATE TEMP VIEW analytics_product_performance AS
                SELECT
                    products.parent_asin,
                    products.main_category,
                    products.product_title,
                    products.store_name,
                    products.price_amount,
                    products.average_rating AS catalog_average_rating,
                    products.rating_count AS catalog_rating_count,
                    COUNT(reviews.review_id)::BIGINT AS review_count,
                    COUNT(DISTINCT reviews.user_id)::BIGINT AS unique_reviewer_count,
                    AVG(reviews.rating)::DOUBLE AS average_rating,
                    AVG(reviews.is_negative_review::INTEGER)::DOUBLE
                        AS negative_review_rate,
                    AVG(reviews.is_positive_review::INTEGER)::DOUBLE
                        AS positive_review_rate,
                    AVG(reviews.verified_purchase::INTEGER)::DOUBLE
                        AS verified_purchase_rate,
                    COALESCE(SUM(reviews.helpful_vote_count), 0)::BIGINT
                        AS helpful_vote_count
                FROM analytics_products AS products
                LEFT JOIN analytics_reviews AS reviews USING (parent_asin)
                GROUP BY ALL;

                CREATE TEMP VIEW analytics_monthly_review_metrics AS
                SELECT
                    review_year,
                    review_month,
                    COUNT(*)::BIGINT AS review_count,
                    COUNT(DISTINCT user_id)::BIGINT AS unique_reviewer_count,
                    AVG(rating)::DOUBLE AS average_rating,
                    AVG(is_negative_review::INTEGER)::DOUBLE AS negative_review_rate,
                    AVG(is_positive_review::INTEGER)::DOUBLE AS positive_review_rate,
                    AVG(verified_purchase::INTEGER)::DOUBLE AS verified_purchase_rate,
                    SUM(helpful_vote_count)::BIGINT AS helpful_vote_count
                FROM analytics_reviews
                GROUP BY review_year, review_month;

                CREATE TEMP VIEW semantic_products AS
                SELECT
                    parent_asin,
                    product_title,
                    store_name,
                    main_category,
                    price_amount,
                    average_rating,
                    category_text,
                    feature_text,
                    description_text,
                    CONCAT_WS(
                        '\n',
                        'Title: ' || product_title,
                        'Store: ' || store_name,
                        'Category: ' || category_text,
                        'Features: ' || feature_text,
                        'Description: ' || description_text
                    ) AS document_text
                FROM analytics_products;

                CREATE TEMP VIEW semantic_reviews AS
                SELECT
                    review_id,
                    parent_asin,
                    rating,
                    review_title,
                    review_text,
                    reviewed_at,
                    is_negative_review,
                    is_positive_review
                FROM analytics_reviews;
            """
        )

    def _require_connection(self) -> duckdb.DuckDBPyConnection:
        if self._connection is None:
            raise RuntimeError("The analytical database is not open.")
        return self._connection


def _build_review_filter_clause(
    metric_filters: ReviewMetricFilters,
) -> tuple[str, list[object]]:
    conditions: list[str] = []
    query_parameters: list[object] = []
    if metric_filters.minimum_review_year is not None:
        conditions.append("review_year >= ?")
        query_parameters.append(metric_filters.minimum_review_year)
    if metric_filters.maximum_review_year is not None:
        conditions.append("review_year <= ?")
        query_parameters.append(metric_filters.maximum_review_year)
    if metric_filters.parent_asin is not None:
        conditions.append("parent_asin = ?")
        query_parameters.append(metric_filters.parent_asin.strip())
    if not conditions:
        return "", query_parameters
    return f"WHERE {' AND '.join(conditions)}", query_parameters


def _escape_sql_literal(literal_text: str) -> str:
    return literal_text.replace("'", "''")


def _optional_float(field_value: object) -> float | None:
    if field_value is None:
        return None
    if isinstance(field_value, bool) or not isinstance(field_value, (int, float)):
        raise TypeError("DuckDB returned a non-numeric metric value.")
    return float(field_value)
