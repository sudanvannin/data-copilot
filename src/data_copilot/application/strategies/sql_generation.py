"""SQL generation strategy contract."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SqlGenerationResult:
    """Structured output produced by an SQL generation strategy."""

    generated_sql: str
    selected_relation_names: tuple[str, ...]
    selected_metric_names: tuple[str, ...]
    confidence_score: float


class SqlGenerationStrategy(Protocol):
    """Generate dialect-specific SQL from a question and catalog context."""

    def generate_sql(
        self,
        question_text: str,
        catalog_context: str,
    ) -> SqlGenerationResult:
        """Generate a structured SQL result without executing it."""
        ...
