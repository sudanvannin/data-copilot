"""Tests for the initial question service."""

import pytest

from data_copilot.application.services.answer_question import AnswerQuestionService
from data_copilot.domain.models import QueryType


class FixedQueryRoutingStrategy:
    """Return a predictable query type for unit tests."""

    def route_question(self, question_text: str) -> QueryType:
        assert question_text
        return QueryType.STRUCTURED_SQL


def test_classifies_question_using_configured_strategy() -> None:
    service = AnswerQuestionService(FixedQueryRoutingStrategy())

    query_type = service.classify_question("  Qual é a nota média?  ")

    assert query_type is QueryType.STRUCTURED_SQL


def test_rejects_question_when_text_is_empty() -> None:
    service = AnswerQuestionService(FixedQueryRoutingStrategy())

    with pytest.raises(ValueError, match="must not be empty"):
        service.classify_question("   ")
