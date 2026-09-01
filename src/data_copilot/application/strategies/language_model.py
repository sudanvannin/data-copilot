"""Language model strategy contract."""

from collections.abc import Mapping
from typing import Protocol


class LanguageModelStrategy(Protocol):
    """Produce structured responses without exposing a provider SDK."""

    def generate_structured_response(
        self,
        prompt_text: str,
    ) -> Mapping[str, object]:
        """Generate a provider-independent structured response."""
        ...
