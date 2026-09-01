"""Tests for dependency-free application settings."""

from pathlib import Path

import pytest

from data_copilot.settings import ApplicationSettings


def test_loads_default_settings_when_environment_is_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    environment_variable_names = (
        "DATA_COPILOT_ENVIRONMENT",
        "DATA_COPILOT_LOG_LEVEL",
        "DATA_COPILOT_DATA_DIRECTORY",
        "DATA_COPILOT_MAX_STORAGE_BYTES",
        "DATA_COPILOT_MAX_RESULT_ROW_COUNT",
        "DATA_COPILOT_QUERY_TIMEOUT_SECONDS",
    )
    for environment_variable_name in environment_variable_names:
        monkeypatch.delenv(environment_variable_name, raising=False)

    application_settings = ApplicationSettings.from_environment()

    assert application_settings.environment == "local"
    assert application_settings.max_storage_bytes == 20_000_000_000
    assert application_settings.max_result_row_count == 200


def test_rejects_non_positive_storage_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATA_COPILOT_MAX_STORAGE_BYTES", "0")

    with pytest.raises(ValueError, match="must be greater than zero"):
        ApplicationSettings.from_environment()


def test_resolves_relative_data_directory() -> None:
    application_settings = ApplicationSettings(data_directory=Path("dataset"))
    project_root = Path.cwd()

    resolved_data_directory = application_settings.resolve_data_directory(project_root)

    assert resolved_data_directory == (project_root / "dataset").resolve()
