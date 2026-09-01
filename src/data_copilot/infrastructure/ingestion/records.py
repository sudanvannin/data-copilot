"""Validation and normalization of source JSON records."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Final, cast

from data_copilot.infrastructure.ingestion.schemas import SOURCE_CATEGORY

MAXIMUM_QUARANTINE_RECORD_LENGTH: Final[int] = 16_384
MINIMUM_RATING: Final[float] = 1.0
MAXIMUM_RATING: Final[float] = 5.0
MAXIMUM_NEGATIVE_RATING: Final[float] = 2.0
MINIMUM_POSITIVE_RATING: Final[float] = 4.0
PRICE_NUMBER_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\d+(?:,\d{3})*(?:\.\d+)?",
)


class SourceRecordValidationError(ValueError):
    """Describe a source record that cannot enter the canonical dataset."""

    def __init__(self, error_code: str, error_message: str) -> None:
        super().__init__(error_message)
        self.error_code = error_code


def parse_json_object(raw_record_text: str) -> Mapping[str, object]:
    """Parse one JSONL line and require an object at its root.

    Args:
        raw_record_text: One complete source line.

    Returns:
        The parsed JSON object.

    Raises:
        SourceRecordValidationError: When the line is invalid JSON or not an object.
    """
    try:
        parsed_record: object = json.loads(raw_record_text)
    except json.JSONDecodeError as error:
        raise SourceRecordValidationError("invalid_json", str(error)) from error

    if not isinstance(parsed_record, dict):
        raise SourceRecordValidationError(
            "invalid_root_type",
            "The JSON root must be an object.",
        )

    return cast("dict[str, object]", parsed_record)


def build_review_record(source_record: Mapping[str, object]) -> dict[str, object]:
    """Validate and normalize one review source object.

    Args:
        source_record: Parsed source fields for one review.

    Returns:
        A canonical review record matching ``REVIEW_SCHEMA``.

    Raises:
        SourceRecordValidationError: When a required field is missing or invalid.
    """
    user_id = _require_non_empty_string(source_record, "user_id")
    asin = _require_non_empty_string(source_record, "asin")
    parent_asin = _require_non_empty_string(source_record, "parent_asin")
    rating = _require_number(source_record, "rating")
    if not MINIMUM_RATING <= rating <= MAXIMUM_RATING:
        raise SourceRecordValidationError(
            "rating_out_of_range",
            f"rating must be between {MINIMUM_RATING} and {MAXIMUM_RATING}.",
        )

    review_timestamp = _require_integer(source_record, "timestamp")
    if review_timestamp <= 0:
        raise SourceRecordValidationError(
            "invalid_timestamp",
            "timestamp must be greater than zero.",
        )
    try:
        reviewed_at = datetime.fromtimestamp(review_timestamp / 1_000, tz=UTC)
    except (OSError, OverflowError, ValueError) as error:
        raise SourceRecordValidationError("invalid_timestamp", str(error)) from error

    review_title = _read_optional_string(source_record, "title")
    review_text = _read_optional_string(source_record, "text")
    verified_purchase = _read_optional_boolean(source_record, "verified_purchase", False)
    helpful_vote_count = _read_optional_non_negative_integer(
        source_record,
        "helpful_vote",
        0,
    )
    review_id = _build_review_id(
        user_id=user_id,
        asin=asin,
        review_timestamp=review_timestamp,
        review_title=review_title,
    )

    return {
        "review_id": review_id,
        "user_id": user_id,
        "asin": asin,
        "parent_asin": parent_asin,
        "rating": rating,
        "review_title": review_title,
        "review_text": review_text,
        "review_timestamp": review_timestamp,
        "reviewed_at": reviewed_at,
        "review_year": reviewed_at.year,
        "review_month": reviewed_at.month,
        "verified_purchase": verified_purchase,
        "helpful_vote_count": helpful_vote_count,
        "is_negative_review": rating <= MAXIMUM_NEGATIVE_RATING,
        "is_positive_review": rating >= MINIMUM_POSITIVE_RATING,
        "source_category": SOURCE_CATEGORY,
    }


def build_product_record(source_record: Mapping[str, object]) -> dict[str, object]:
    """Validate and normalize one product source object.

    Args:
        source_record: Parsed source fields for one product.

    Returns:
        A canonical product record matching ``PRODUCT_SCHEMA``.

    Raises:
        SourceRecordValidationError: When a required field is missing or invalid.
    """
    parent_asin = _require_non_empty_string(source_record, "parent_asin")
    product_title = _require_non_empty_string(source_record, "title")
    average_rating = _read_optional_number(source_record, "average_rating")
    if average_rating is not None and not 0.0 <= average_rating <= MAXIMUM_RATING:
        raise SourceRecordValidationError(
            "average_rating_out_of_range",
            f"average_rating must be between 0 and {MAXIMUM_RATING}.",
        )

    price_amount = _read_optional_price(source_record)
    if price_amount is not None and price_amount < 0:
        raise SourceRecordValidationError(
            "negative_price",
            "price must not be negative.",
        )

    return {
        "parent_asin": parent_asin,
        "main_category": _read_optional_string(source_record, "main_category"),
        "product_title": product_title,
        "store_name": _read_optional_string(source_record, "store"),
        "price_amount": price_amount,
        "average_rating": average_rating,
        "rating_count": _read_optional_non_negative_integer(
            source_record,
            "rating_number",
            0,
        ),
        "description_text": _join_string_items(source_record, "description", "\n"),
        "feature_text": _join_string_items(source_record, "features", "\n"),
        "category_text": _join_string_items(source_record, "categories", " > "),
        "details_json": _serialize_optional_json(source_record.get("details")),
        "bought_together_json": _serialize_optional_json(source_record.get("bought_together")),
    }


def build_quarantine_record(
    source_file_name: str,
    source_line_number: int,
    validation_error: SourceRecordValidationError,
    raw_record_text: str,
) -> dict[str, object]:
    """Create a bounded diagnostic record for an invalid source line.

    Args:
        source_file_name: Name of the gzip being processed.
        source_line_number: One-based line number in the source.
        validation_error: Structured validation failure.
        raw_record_text: Original JSONL line.

    Returns:
        A quarantine record with bounded raw content.
    """
    normalized_raw_record_text = raw_record_text.rstrip("\r\n")
    is_raw_record_truncated = len(normalized_raw_record_text) > MAXIMUM_QUARANTINE_RECORD_LENGTH
    return {
        "source_file": source_file_name,
        "source_line_number": source_line_number,
        "error_code": validation_error.error_code,
        "error_message": str(validation_error),
        "raw_record_text": normalized_raw_record_text[:MAXIMUM_QUARANTINE_RECORD_LENGTH],
        "is_raw_record_truncated": is_raw_record_truncated,
    }


def _build_review_id(
    user_id: str,
    asin: str,
    review_timestamp: int,
    review_title: str,
) -> str:
    identity_text = "\x1f".join((user_id, asin, str(review_timestamp), review_title))
    return hashlib.sha256(identity_text.encode("utf-8")).hexdigest()


def _require_non_empty_string(source_record: Mapping[str, object], field_name: str) -> str:
    field_value = source_record.get(field_name)
    if not isinstance(field_value, str) or not field_value.strip():
        raise SourceRecordValidationError(
            "missing_required_string",
            f"{field_name} must be a non-empty string.",
        )
    return field_value.strip()


def _read_optional_string(source_record: Mapping[str, object], field_name: str) -> str:
    field_value = source_record.get(field_name)
    if field_value is None:
        return ""
    if not isinstance(field_value, str):
        raise SourceRecordValidationError(
            "invalid_string",
            f"{field_name} must be a string when present.",
        )
    return field_value.strip()


def _require_number(source_record: Mapping[str, object], field_name: str) -> float:
    field_value = source_record.get(field_name)
    if isinstance(field_value, bool) or not isinstance(field_value, (int, float)):
        raise SourceRecordValidationError(
            "invalid_number",
            f"{field_name} must be numeric.",
        )
    return float(field_value)


def _read_optional_number(
    source_record: Mapping[str, object],
    field_name: str,
) -> float | None:
    field_value = source_record.get(field_name)
    if field_value is None:
        return None
    if isinstance(field_value, bool) or not isinstance(field_value, (int, float)):
        raise SourceRecordValidationError(
            "invalid_number",
            f"{field_name} must be numeric when present.",
        )
    return float(field_value)


def _read_optional_price(source_record: Mapping[str, object]) -> float | None:
    field_value = source_record.get("price")
    if field_value is None:
        return None
    if isinstance(field_value, bool):
        raise SourceRecordValidationError(
            "invalid_number",
            "price must be numeric when present.",
        )
    if isinstance(field_value, (int, float)):
        return float(field_value)
    if isinstance(field_value, str):
        price_match = PRICE_NUMBER_PATTERN.search(field_value)
        if price_match is None:
            return None
        return float(price_match.group(0).replace(",", ""))
    raise SourceRecordValidationError(
        "invalid_number",
        "price must be numeric when present.",
    )


def _require_integer(source_record: Mapping[str, object], field_name: str) -> int:
    field_value = source_record.get(field_name)
    if isinstance(field_value, bool) or not isinstance(field_value, int):
        raise SourceRecordValidationError(
            "invalid_integer",
            f"{field_name} must be an integer.",
        )
    return field_value


def _read_optional_non_negative_integer(
    source_record: Mapping[str, object],
    field_name: str,
    default_count: int,
) -> int:
    field_value = source_record.get(field_name)
    if field_value is None:
        return default_count
    if isinstance(field_value, bool) or not isinstance(field_value, int) or field_value < 0:
        raise SourceRecordValidationError(
            "invalid_non_negative_integer",
            f"{field_name} must be a non-negative integer when present.",
        )
    return field_value


def _read_optional_boolean(
    source_record: Mapping[str, object],
    field_name: str,
    default_value: bool,
) -> bool:
    field_value = source_record.get(field_name)
    if field_value is None:
        return default_value
    if not isinstance(field_value, bool):
        raise SourceRecordValidationError(
            "invalid_boolean",
            f"{field_name} must be a boolean when present.",
        )
    return field_value


def _join_string_items(
    source_record: Mapping[str, object],
    field_name: str,
    separator: str,
) -> str:
    field_value = source_record.get(field_name)
    if field_value is None:
        return ""
    if isinstance(field_value, str) or not isinstance(field_value, Sequence):
        raise SourceRecordValidationError(
            "invalid_string_list",
            f"{field_name} must be a list of strings when present.",
        )

    normalized_items: list[str] = []
    for item in field_value:
        if not isinstance(item, str):
            raise SourceRecordValidationError(
                "invalid_string_list",
                f"{field_name} must contain only strings.",
            )
        if normalized_item := item.strip():
            normalized_items.append(normalized_item)
    return separator.join(normalized_items)


def _serialize_optional_json(field_value: object) -> str | None:
    if field_value is None:
        return None
    return json.dumps(
        field_value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
