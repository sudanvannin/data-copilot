"""Command-line entry point for the Data Copilot."""

from data_copilot.infrastructure.observability import (
    configure_structured_logging,
    get_structured_logger,
)
from data_copilot.settings import ApplicationSettings


def main() -> None:
    """Load settings and report readiness through a structured event."""
    application_settings = ApplicationSettings.from_environment()
    configure_structured_logging(application_settings.log_level)
    application_logger = get_structured_logger(__name__)
    application_logger.info(
        "application_scaffold_ready",
        environment=application_settings.environment,
        storage_limit_bytes=application_settings.max_storage_bytes,
    )


if __name__ == "__main__":
    main()
