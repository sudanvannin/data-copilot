"""Embedding strategy contract."""

from collections.abc import Sequence
from typing import Protocol


class EmbeddingStrategy(Protocol):
    """Generate vector representations without exposing a provider SDK."""

    def embed_documents(
        self,
        document_texts: Sequence[str],
    ) -> list[list[float]]:
        """Generate embeddings for documents that may be persisted."""
        ...

    def embed_query(self, query_text: str) -> list[float]:
        """Generate an embedding for a single search query."""
        ...
