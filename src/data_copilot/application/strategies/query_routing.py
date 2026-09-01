"""Question routing strategy contract."""

from typing import Protocol

from data_copilot.domain.models import QueryType


class QueryRoutingStrategy(Protocol):
    """Classify a question into one supported execution path."""

    def route_question(self, question_text: str) -> QueryType:
        """Return the execution route for a normalized question."""
        ...
