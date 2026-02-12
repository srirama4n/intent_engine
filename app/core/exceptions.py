"""Custom exceptions for the Intent Engine."""


class IntentEngineError(Exception):
    """Base exception for all intent-engine errors."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class StateError(IntentEngineError):
    """State store (Redis/MongoDB) read/write failed."""


class NLPServiceError(IntentEngineError):
    """NLP (spaCy / entity extraction) failed."""


class ConversationError(IntentEngineError):
    """Conversation or orchestration processing failed."""
