"""Validate Phase 4 analytical views against the complete local dataset."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from data_copilot.infrastructure.database import DuckDbAnalyticsDatabase
from data_copilot.infrastructure.database.validation import validate_analytics_database
from data_copilot.infrastructure.observability import (
    configure_structured_logging,
    get_structured_logger,
)
from data_copilot.settings import ApplicationSettings

ANALYTICS_VALIDATION_MANIFEST_FILE_NAME = "analytics_validation.json"


def main() -> int:
    """Execute all analytical invariants and write a local validation manifest."""
    project_root = Path(__file__).resolve().parents[1]
    application_settings = ApplicationSettings.from_environment()
    configure_structured_logging(application_settings.log_level)
    validation_logger = get_structured_logger(__name__)

    with DuckDbAnalyticsDatabase(project_root) as analytics_database:
        validation_report = validate_analytics_database(analytics_database)

    manifest_path = project_root / "data" / "manifests" / ANALYTICS_VALIDATION_MANIFEST_FILE_NAME
    manifest_payload = {
        "status": "completed",
        "validated_at": datetime.now(UTC).isoformat(),
        **asdict(validation_report),
    }
    partial_manifest_path = manifest_path.with_suffix(".json.part")
    partial_manifest_path.write_text(
        json.dumps(manifest_payload, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    partial_manifest_path.replace(manifest_path)
    validation_logger.info(
        "analytics_validation_completed",
        analytical_review_count=validation_report.analytical_review_count,
        duplicate_review_count=validation_report.duplicate_review_count,
        product_count=validation_report.product_count,
        manifest_path=str(manifest_path),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
