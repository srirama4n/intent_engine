"""Session and Event types: session = state (key-value) + events (history)."""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Event:
    """One turn in the conversation (append-only history)."""
    role: str  # "user" | "assistant"
    message: str


@dataclass
class Session:
    """
    Current conversation thread.
    - state: key-value scratchpad (session-scoped; use "user:" prefix for user-level).
    - events: chronological conversation history (append-only).
    """
    user_id: str
    session_id: str
    state: dict[str, Any] = field(default_factory=dict)
    events: list[Event] = field(default_factory=list)

    def to_history_format(self) -> list[dict]:
        """Return events as list of {role, message} for context builder."""
        return [{"role": e.role, "message": e.message} for e in self.events]
