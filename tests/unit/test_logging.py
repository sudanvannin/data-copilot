"""Tests for structured application logging."""

import json

import pytest

from data_copilot.infrastructure.observability import (
    configure_structured_logging,
    get_structured_logger,
)


def test_writes_structured_json_event(capsys: pytest.CaptureFixture[str]) -> None:
    configure_structured_logging("INFO")
    application_logger = get_structured_logger("test_component")

    application_logger.info("component_ready", item_count=3)

    captured_log_payload = json.loads(capsys.readouterr().out)
    assert captured_log_payload["event"] == "component_ready"
    assert captured_log_payload["item_count"] == 3
    assert captured_log_payload["level"] == "info"
    assert captured_log_payload["logger_name"] == "test_component"
    assert captured_log_payload["timestamp"].endswith("Z")


def test_rejects_unknown_log_level() -> None:
    with pytest.raises(ValueError, match="Unsupported log level"):
        configure_structured_logging("verbose")
