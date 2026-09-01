"""Retrieval strategy contract."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RetrievalCandidate:
    """Provider-independent result returned by a retrieval strategy."""

    candidate_id: str
    relevance_score: float
    source_name: str


class RetrievalStrategy(Protocol):
    """Retrieve candidates for a natural-language question."""

    def retrieve_candidates(
        self,
        question_text: str,
        maximum_candidate_count: int,
    ) -> list[RetrievalCandidate]:
        """Return the most relevant candidates within the requested limit."""
        ...
