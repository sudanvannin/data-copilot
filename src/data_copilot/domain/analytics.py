"""Immutable models returned by the analytical database layer."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReviewMetricFilters:
    """Optional dimensions accepted by official review metrics."""

    minimum_review_year: int | None = None
    maximum_review_year: int | None = None
    parent_asin: str | None = None

    def __post_init__(self) -> None:
        """Validate filter ranges before they reach SQL execution."""
        if self.minimum_review_year is not None and self.minimum_review_year <= 0:
            raise ValueError("minimum_review_year must be greater than zero.")
        if self.maximum_review_year is not None and self.maximum_review_year <= 0:
            raise ValueError("maximum_review_year must be greater than zero.")
        if (
            self.minimum_review_year is not None
            and self.maximum_review_year is not None
            and self.minimum_review_year > self.maximum_review_year
        ):
            raise ValueError("minimum_review_year must not be greater than maximum_review_year.")
        if self.parent_asin is not None and not self.parent_asin.strip():
            raise ValueError("parent_asin must not be empty when provided.")


@dataclass(frozen=True, slots=True)
class ReviewMetrics:
    """Official metrics calculated over deduplicated analytical reviews."""

    review_count: int
    unique_reviewer_count: int
    average_rating: float | None
    negative_review_count: int
    negative_review_rate: float | None
    positive_review_count: int
    positive_review_rate: float | None
    verified_purchase_count: int
    verified_purchase_rate: float | None
    helpful_vote_count: int


@dataclass(frozen=True, slots=True)
class ProductMetrics:
    """Official product-level metrics."""

    product_count: int
    priced_product_count: int
    average_product_price: float | None


@dataclass(frozen=True, slots=True)
class ReferenceQueryResult:
    """Bounded result produced by an approved reference query."""

    query_name: str
    column_names: tuple[str, ...]
    rows: tuple[tuple[object, ...], ...]


@dataclass(frozen=True, slots=True)
class QueryTiming:
    """Wall-clock duration for one analytical validation query."""

    query_name: str
    duration_seconds: float


@dataclass(frozen=True, slots=True)
class AnalyticsRelationCounts:
    """Counts used to reconcile analytical views with their physical sources."""

    source_review_count: int
    analytical_review_count: int
    distinct_review_id_count: int
    product_count: int
    distinct_product_count: int
    unmatched_review_count: int
    monthly_review_count: int


@dataclass(frozen=True, slots=True)
class AnalyticsValidationReport:
    """Reconciled counts and timings for the complete analytical layer."""

    authorized_relation_names: tuple[str, ...]
    source_review_count: int
    analytical_review_count: int
    duplicate_review_count: int
    distinct_review_id_count: int
    product_count: int
    distinct_product_count: int
    unmatched_review_count: int
    monthly_review_count: int
    review_metrics: ReviewMetrics
    product_metrics: ProductMetrics
    reference_query_row_counts: tuple[tuple[str, int], ...]
    query_timings: tuple[QueryTiming, ...]
