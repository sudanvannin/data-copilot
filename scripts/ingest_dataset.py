"""Run the Phase 3 streaming ingestion pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from data_copilot.infrastructure.ingestion import ingest_dataset
from data_copilot.infrastructure.observability import configure_structured_logging
from data_copilot.settings import ApplicationSettings


def parse_arguments() -> argparse.Namespace:
    """Parse command-line options for bounded ingestion."""
    argument_parser = argparse.ArgumentParser(
        description="Stream Amazon Reviews gzip files into canonical Parquet datasets.",
    )
    argument_parser.add_argument(
        "--batch-row-count",
        type=int,
        default=25_000,
        help="Maximum accepted records retained before each Parquet flush.",
    )
    return argument_parser.parse_args()


def main() -> int:
    """Load settings and execute the complete Phase 3 ingestion."""
    arguments = parse_arguments()
    project_root = Path(__file__).resolve().parents[1]
    application_settings = ApplicationSettings.from_environment()
    configure_structured_logging(application_settings.log_level)
    ingest_dataset(
        project_root,
        batch_row_count=arguments.batch_row_count,
        maximum_storage_bytes=application_settings.max_storage_bytes,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
