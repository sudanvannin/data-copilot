"""Structured logging configuration for local application processes."""

from __future__ import annotations

import logging
import sys
from typing import cast

import structlog
from structlog.typing import FilteringBoundLogger


def configure_structured_logging(log_level: str) -> None:
    """Configure JSON logs with a minimum severity.

    Args:
        log_level: Standard Python logging level name.

    Raises:
        ValueError: When ``log_level`` is not a recognized level name.
    """
    normalized_log_level = log_level.strip().upper()
    log_levels_by_name = logging.getLevelNamesMapping()
    log_level_number = log_levels_by_name.get(normalized_log_level)
    if log_level_number is None:
        message = f"Unsupported log level: {log_level}."
        raise ValueError(message)

    structlog.configure(
        processors=(
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(
                fmt="iso",
                utc=True,
                key="timestamp",
            ),
            structlog.processors.JSONRenderer(),
        ),
        wrapper_class=structlog.make_filtering_bound_logger(log_level_number),
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=False,
    )


def get_structured_logger(logger_name: str) -> FilteringBoundLogger:
    """Create a named logger using the active structured configuration.

    Args:
        logger_name: Stable component name included in every event.

    Returns:
        A configured structured logger bound to the component name.
    """
    logger = structlog.get_logger().bind(logger_name=logger_name)
    return cast("FilteringBoundLogger", logger)
