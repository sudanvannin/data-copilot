"""Canonical Arrow schemas for the Phase 3 ingestion outputs."""

from typing import Final

import pyarrow as pa

PIPELINE_VERSION: Final[str] = "1.0.0"
SOURCE_CATEGORY: Final[str] = "Video Games"

REVIEW_SCHEMA: Final[pa.Schema] = pa.schema(
    (
        pa.field("review_id", pa.string(), nullable=False),
        pa.field("user_id", pa.string(), nullable=False),
        pa.field("asin", pa.string(), nullable=False),
        pa.field("parent_asin", pa.string(), nullable=False),
        pa.field("rating", pa.float32(), nullable=False),
        pa.field("review_title", pa.string(), nullable=False),
        pa.field("review_text", pa.string(), nullable=False),
        pa.field("review_timestamp", pa.int64(), nullable=False),
        pa.field("reviewed_at", pa.timestamp("ms", tz="UTC"), nullable=False),
        pa.field("review_year", pa.int16(), nullable=False),
        pa.field("review_month", pa.int8(), nullable=False),
        pa.field("verified_purchase", pa.bool_(), nullable=False),
        pa.field("helpful_vote_count", pa.int64(), nullable=False),
        pa.field("is_negative_review", pa.bool_(), nullable=False),
        pa.field("is_positive_review", pa.bool_(), nullable=False),
        pa.field("source_category", pa.string(), nullable=False),
    )
)

PRODUCT_SCHEMA: Final[pa.Schema] = pa.schema(
    (
        pa.field("parent_asin", pa.string(), nullable=False),
        pa.field("main_category", pa.string(), nullable=False),
        pa.field("product_title", pa.string(), nullable=False),
        pa.field("store_name", pa.string(), nullable=False),
        pa.field("price_amount", pa.float64()),
        pa.field("average_rating", pa.float32()),
        pa.field("rating_count", pa.int64(), nullable=False),
        pa.field("description_text", pa.string(), nullable=False),
        pa.field("feature_text", pa.string(), nullable=False),
        pa.field("category_text", pa.string(), nullable=False),
        pa.field("details_json", pa.string()),
        pa.field("bought_together_json", pa.string()),
    )
)

QUARANTINE_SCHEMA: Final[pa.Schema] = pa.schema(
    (
        pa.field("source_file", pa.string(), nullable=False),
        pa.field("source_line_number", pa.int64(), nullable=False),
        pa.field("error_code", pa.string(), nullable=False),
        pa.field("error_message", pa.string(), nullable=False),
        pa.field("raw_record_text", pa.string(), nullable=False),
        pa.field("is_raw_record_truncated", pa.bool_(), nullable=False),
    )
)
