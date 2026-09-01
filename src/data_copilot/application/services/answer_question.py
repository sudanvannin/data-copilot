"""Application service responsible for classifying an incoming question."""

from data_copilot.application.strategies.query_routing import QueryRoutingStrategy
from data_copilot.domain.models import QueryType


class AnswerQuestionService:
    """Coordinate the first decision in the question-answering workflow."""

    def __init__(self, query_routing_strategy: QueryRoutingStrategy) -> None:
        self._query_routing_strategy = query_routing_strategy

    def classify_question(self, question_text: str) -> QueryType:
        """Classify a question without executing SQL or external tools."""
        normalized_question_text = question_text.strip()
        if not normalized_question_text:
            raise ValueError("question_text must not be empty.")

        return self._query_routing_strategy.route_question(normalized_question_text)
