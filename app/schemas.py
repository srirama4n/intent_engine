"""Request/response schemas and validation (API + Conversation)."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ----- Intent classification API -----
class IntentRequest(BaseModel):
    """Request for intent classification."""

    text: str = Field(..., min_length=1, max_length=4096, description="Input text to classify")
    context: str = Field("", max_length=8192, description="Optional context (e.g. conversation history)")

    model_config = {"json_schema_extra": {"example": {"text": "What's my checking account balance?", "context": ""}}}


class IntentResponse(BaseModel):
    """Intent classification result."""

    intent: str = Field(..., description="Classified intent")
    confidence: float = Field(..., ge=0, le=1, description="Confidence score")

    model_config = {"json_schema_extra": {"example": {"intent": "check_balance", "confidence": 0.85}}}


# ----- Entity identification API -----
class EntityRequest(BaseModel):
    """Request for entity extraction."""

    text: str = Field(..., min_length=1, max_length=4096, description="Input text to extract entities from")

    model_config = {"json_schema_extra": {"example": {"text": "Transfer 100 dollars to John"}}}


class EntityResponse(BaseModel):
    """Entity extraction result."""

    entities: list[dict[str, str]] = Field(
        default_factory=list,
        description="List of {text, label} from NER",
    )
    matched: list[dict[str, str]] = Field(
        default_factory=list,
        description="List of {text, pattern_id} from rule matcher",
    )
    regex: dict[str, str] = Field(
        default_factory=dict,
        description="Regex pattern name -> extracted value",
    )

    model_config = {"json_schema_extra": {"example": {"entities": [{"text": "John", "label": "PERSON"}], "matched": [], "regex": {"amount_plain": "100"}}}}


# ----- Conversation (normalized payload) -----
class ConversationRequest(BaseModel):
    """Normalized conversation payload from API."""

    user_id: str = Field(..., min_length=1, max_length=128, description="User identifier")
    session_id: str = Field(..., min_length=1, max_length=128, description="Session identifier")
    message: str = Field(..., min_length=1, max_length=4096, description="User message")

    model_config = {"json_schema_extra": {"example": {"user_id": "U123", "session_id": "S789", "message": "What's my checking account balance?"}}}


class ConversationResponse(BaseModel):
    """Response from dialogue pipeline."""

    reply: str
    intent: str | None = None
    entities: dict[str, Any] = Field(default_factory=dict)
    missing_slots: list[str] = Field(default_factory=list)
    state: dict[str, Any] | None = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
