"""Typed application settings for the local MVP."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Self

DEFAULT_ENVIRONMENT: Final[str] = "local"
DEFAULT_LOG_LEVEL: Final[str] = "INFO"
DEFAULT_DATA_DIRECTORY: Final[Path] = Path("data")
DEFAULT_MAX_STORAGE_BYTES: Final[int] = 20_000_000_000
DEFAULT_MAX_RESULT_ROW_COUNT: Final[int] = 200
DEFAULT_QUERY_TIMEOUT_SECONDS: Final[int] = 15


def _read_positive_integer(
    environment_variable_name: str,
    default_value: int,
) -> int:
    raw_value = os.getenv(environment_variable_name)
    if raw_value is None:
        return default_value

    parsed_value = int(raw_value)
    if parsed_value <= 0:
        message = f"{environment_variable_name} must be greater than zero."
        raise ValueError(message)

    return parsed_value


@dataclass(frozen=True, slots=True)
class ApplicationSettings:
    """Configuration values that are safe to load without external dependencies."""

    environment: str = DEFAULT_ENVIRONMENT
    log_level: str = DEFAULT_LOG_LEVEL
    data_directory: Path = DEFAULT_DATA_DIRECTORY
    max_storage_bytes: int = DEFAULT_MAX_STORAGE_BYTES
    max_result_row_count: int = DEFAULT_MAX_RESULT_ROW_COUNT
    query_timeout_seconds: int = DEFAULT_QUERY_TIMEOUT_SECONDS

    @classmethod
    def from_environment(cls) -> Self:
        """Build settings from DATA_COPILOT-prefixed environment variables."""
        return cls(
            environment=os.getenv(
                "DATA_COPILOT_ENVIRONMENT",
                DEFAULT_ENVIRONMENT,
            ),
            log_level=os.getenv(
                "DATA_COPILOT_LOG_LEVEL",
                DEFAULT_LOG_LEVEL,
            ).upper(),
            data_directory=Path(
                os.getenv(
                    "DATA_COPILOT_DATA_DIRECTORY",
                    str(DEFAULT_DATA_DIRECTORY),
                )
            ),
            max_storage_bytes=_read_positive_integer(
                "DATA_COPILOT_MAX_STORAGE_BYTES",
                DEFAULT_MAX_STORAGE_BYTES,
            ),
            max_result_row_count=_read_positive_integer(
                "DATA_COPILOT_MAX_RESULT_ROW_COUNT",
                DEFAULT_MAX_RESULT_ROW_COUNT,
            ),
            query_timeout_seconds=_read_positive_integer(
                "DATA_COPILOT_QUERY_TIMEOUT_SECONDS",
                DEFAULT_QUERY_TIMEOUT_SECONDS,
            ),
        )

    def resolve_data_directory(self, project_root: Path) -> Path:
        """Resolve the configured data directory against the project root."""
        if self.data_directory.is_absolute():
            return self.data_directory.resolve()

        return (project_root / self.data_directory).resolve()
