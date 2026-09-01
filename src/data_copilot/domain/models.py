"""Small immutable domain models."""

from dataclasses import dataclass
from enum import StrEnum


class QueryType(StrEnum):
    """Supported question execution paths."""

    STRUCTURED_SQL = "structured_sql"
    SEMANTIC_SEARCH = "semantic_search"
    HYBRID = "hybrid"
    OUT_OF_SCOPE = "out_of_scope"
    UNSAFE = "unsafe"


@dataclass(frozen=True, slots=True)
class Question:
    """Normalized question received by the application."""

    question_id: str
    question_text: str
