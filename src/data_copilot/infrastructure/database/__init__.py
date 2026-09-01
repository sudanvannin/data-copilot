"""Analytical database adapters."""

from data_copilot.infrastructure.database.analytics import (
    AUTHORIZED_RELATION_NAMES,
    DuckDbAnalyticsDatabase,
)

__all__ = ["AUTHORIZED_RELATION_NAMES", "DuckDbAnalyticsDatabase"]
