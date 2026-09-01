"""Tests for analytical metric filters."""

import pytest

from data_copilot.domain.analytics import ReviewMetricFilters


def test_accepts_bounded_review_year_range() -> None:
    metric_filters = ReviewMetricFilters(
        minimum_review_year=2020,
        maximum_review_year=2023,
        parent_asin="PRODUCT-1",
    )

    assert metric_filters.minimum_review_year == 2020
    assert metric_filters.maximum_review_year == 2023


def test_rejects_inverted_review_year_range() -> None:
    with pytest.raises(ValueError, match="must not be greater"):
        ReviewMetricFilters(
            minimum_review_year=2023,
            maximum_review_year=2020,
        )


def test_rejects_empty_parent_asin_filter() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        ReviewMetricFilters(parent_asin="  ")
