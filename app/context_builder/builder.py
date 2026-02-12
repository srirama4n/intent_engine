"""Builds structured context from current message and history (and optional slots)."""
from app.core.logging import get_logger

logger = get_logger(__name__)


def build_context(
    current_message: str,
    history: list[dict],
    *,
    last_n_messages: int = 5,
    include_slots: bool = True,
    slots: dict | None = None,
    system_prompt_prefix: str | None = None,
) -> str:
    """
    Build a single string context for NLP (e.g. spaCy).
    Controls: how many previous messages, whether to include structured slots, system prompt.
    """
    parts = []
    if system_prompt_prefix:
        parts.append(system_prompt_prefix)
    turns = history[-last_n_messages:] if history else []
    for turn in turns:
        role = turn.get("role", "user")
        msg = turn.get("message", "")
        parts.append(f"{role}: {msg}")
    parts.append(current_message)
    if include_slots and slots:
        slot_str = " ".join(f"{k}={v}" for k, v in slots.items())
        if slot_str:
            parts.append(f"[slots: {slot_str}]")
    result = " ".join(parts)
    logger.debug("context_built", last_n=last_n_messages, slots_included=bool(slots), context_len=len(result))
    return result
