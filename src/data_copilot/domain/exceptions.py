"""Domain-specific exceptions."""


class DataCopilotError(Exception):
    """Base exception for expected application failures."""


class StorageBudgetExceededError(DataCopilotError):
    """Raised when a local operation would exceed the storage budget."""


class UnsafeSqlError(DataCopilotError):
    """Raised when generated SQL violates a safety rule."""
