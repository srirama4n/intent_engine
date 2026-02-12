"""Dialogue orchestrator: slot filling and fulfillment from MongoDB dialogue_config (Dialogflow CX style)."""
import asyncio
from dataclasses import dataclass
from typing import Any

from app.intent import get_intent_classifier
from app.nlp import get_entity_extractor
from app.core.logging import get_logger
from app.core.exceptions import NLPServiceError, ConversationError
from app.core.dialogue_config import (
    get_required_slots,
    get_label_to_slot,
    get_slot_prompts,
    get_fulfill_messages,
)

logger = get_logger(__name__)


@dataclass
class OrchestratorResult:
    reply: str
    intent: str | None
    entities: dict[str, Any]
    missing_slots: list[str]
    state: dict[str, Any] | None


class DialogueOrchestrator:
    """Orchestrates intent, entity extraction, slot filling. Config from dialogue_config collection."""

    def __init__(
        self,
        intent_classifier=None,
        entity_extractor=None,
    ):
        self.intent_clf = intent_classifier or get_intent_classifier()
        self.entity_extractor = entity_extractor or get_entity_extractor()

    async def handle(
        self,
        user_id: str,
        session_id: str,
        message: str,
        context: str,
        current_state: dict[str, Any] | None,
    ) -> OrchestratorResult:
        state = current_state or {}
        intent = state.get("intent")
        entities = dict(state.get("entities", {}))

        # 1) Intent (run in thread pool to avoid blocking event loop)
        if not intent or state.get("confirmed_intent") is not True:
            try:
                intent, conf = await asyncio.to_thread(self.intent_clf.classify, message, context)
            except Exception as e:
                logger.exception("intent_classify_failed", message_preview=message[:50], error=str(e))
                raise ConversationError("Intent classification failed", details={"error": str(e)}) from e
            state["intent"] = intent
            if conf < 0.5:
                intent = "unknown"
            logger.debug("intent_classified", intent=intent, confidence=conf)

        # 2) Entity extraction (run in thread pool; spaCy/regex can be CPU-heavy)
        label_to_slot = get_label_to_slot()
        try:
            extracted = await asyncio.to_thread(self.entity_extractor.process, message)
        except Exception as e:
            logger.exception("entity_extraction_failed", message_preview=message[:50], error=str(e))
            raise NLPServiceError("Entity extraction failed", details={"error": str(e)}) from e

        for (text, label) in extracted["entities"]:
            slot = label_to_slot.get(label)
            if slot and slot not in entities:
                entities[slot] = text
        for span_text, pattern_id in extracted["matched"]:
            slot = label_to_slot.get(pattern_id)
            if slot and slot not in entities:
                entities[slot] = span_text
        for key, val in extracted.get("regex", {}).items():
            slot = label_to_slot.get(key)
            if slot and slot not in entities:
                entities[slot] = val
        state["entities"] = entities
        logger.debug("entities_merged", entities=entities, extracted_keys=list(extracted.keys()))

        # 3) Required slots (from DB)
        required_slots = get_required_slots()
        required = required_slots.get(intent, [])
        missing_slots = [s for s in required if not entities.get(s)]

        # 4) Follow-up: ask for first missing slot (slot_prompts from DB)
        if missing_slots:
            reply = self._ask_for_slot(missing_slots[0])
            state["missing_slots"] = missing_slots
            logger.debug("slot_filling", missing_slots=missing_slots, asking_for=missing_slots[0])
            return OrchestratorResult(
                reply=reply,
                intent=intent,
                entities=entities,
                missing_slots=missing_slots,
                state=state,
            )

        # 5) All slots filled: fulfill (fulfill_messages from DB)
        state["missing_slots"] = []
        state["confirmed_intent"] = True
        reply = self._fulfill(intent, entities)
        logger.debug("fulfill", intent=intent, entities=entities)
        return OrchestratorResult(
            reply=reply,
            intent=intent,
            entities=entities,
            missing_slots=[],
            state=state,
        )

    def _ask_for_slot(self, slot: str) -> str:
        prompts = get_slot_prompts()
        return prompts.get(slot, f"Please provide {slot.replace('_', ' ')}.")

    def _fulfill(self, intent: str, entities: dict[str, Any]) -> str:
        templates = get_fulfill_messages()
        # Defaults for placeholders so template doesn't KeyError
        defaults = {"account_type": "your account", "amount": "?", "recipient": "?", "payee": "?", "card_last_four": "?"}
        fill = {**defaults, **entities}
        template = templates.get(intent) or templates.get("unknown", "I'm not sure how to help with that.")
        try:
            return template.format(**fill)
        except KeyError:
            return template.format(**defaults)
