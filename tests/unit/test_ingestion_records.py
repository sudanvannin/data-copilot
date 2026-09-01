"""Tests for canonical ingestion record builders."""

import pytest

from data_copilot.infrastructure.ingestion.records import (
    SourceRecordValidationError,
    build_product_record,
    build_review_record,
)


def test_builds_deterministic_review_with_derived_fields() -> None:
    source_record: dict[str, object] = {
        "rating": 1.0,
        "title": "Not recommended",
        "text": "Stopped working.",
        "asin": "VARIANT-1",
        "parent_asin": "PRODUCT-1",
        "user_id": "USER-1",
        "timestamp": 1_690_000_000_000,
        "helpful_vote": 2,
        "verified_purchase": True,
    }

    first_review_record = build_review_record(source_record)
    second_review_record = build_review_record(source_record)

    assert first_review_record["review_id"] == second_review_record["review_id"]
    assert first_review_record["review_year"] == 2023
    assert first_review_record["is_negative_review"] is True
    assert first_review_record["is_positive_review"] is False
    assert first_review_record["helpful_vote_count"] == 2


def test_rejects_review_when_rating_is_out_of_range() -> None:
    source_record: dict[str, object] = {
        "rating": 6,
        "asin": "VARIANT-1",
        "parent_asin": "PRODUCT-1",
        "user_id": "USER-1",
        "timestamp": 1_690_000_000_000,
    }

    with pytest.raises(SourceRecordValidationError, match="rating must be between"):
        build_review_record(source_record)


def test_builds_product_with_normalized_text_and_json() -> None:
    source_record: dict[str, object] = {
        "parent_asin": "PRODUCT-1",
        "title": "Space Game",
        "main_category": "Video Games",
        "store": "Studio",
        "price": "from 39.90",
        "average_rating": 4.5,
        "rating_number": 100,
        "description": ["Explore", "Build"],
        "features": ["Single player", "Controller support"],
        "categories": ["Video Games", "PC"],
        "details": {"Language": "English"},
        "bought_together": None,
    }

    product_record = build_product_record(source_record)

    assert product_record["description_text"] == "Explore\nBuild"
    assert product_record["category_text"] == "Video Games > PC"
    assert product_record["details_json"] == '{"Language":"English"}'
    assert product_record["bought_together_json"] is None
    assert product_record["price_amount"] == 39.9


def test_treats_unavailable_textual_price_as_missing() -> None:
    source_record: dict[str, object] = {
        "parent_asin": "PRODUCT-1",
        "title": "Space Game",
        "price": "—",
    }

    product_record = build_product_record(source_record)

    assert product_record["price_amount"] is None
