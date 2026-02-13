"""Conversation service: normalizes request and passes to orchestrator (session/state)."""
from app.context_builder import build_context
from app.orchestrator import DialogueOrchestrator, OrchestratorResult
from app.schemas import ConversationRequest, ConversationResponse
from app.state import SessionManager, get_state_manager
from app.core.exceptions import ConversationError, StateError
from app.core.logging import get_logger

logger = get_logger(__name__)


class ConversationService:
    """Handles session/user, request normalization, and delegates to orchestrator."""

    def __init__(
        self,
        state_manager: SessionManager | None = None,
        orchestrator: DialogueOrchestrator | None = None,
    ):
        self.session_manager = state_manager or get_state_manager()
        self.orchestrator = orchestrator or DialogueOrchestrator()

    async def process(self, payload: ConversationRequest) -> ConversationResponse:
        """Normalize and process one conversation turn (session = state + events)."""
        user_id = payload.user_id
        session_id = payload.session_id
        message = payload.message.strip()

        logger.info(
            "conversation_start",
            user_id=user_id,
            session_id=session_id,
            message_preview=message[:100] + ("..." if len(message) > 100 else ""),
        )

        try:
            session = await self.session_manager.get_session(user_id, session_id)
        except Exception as e:
            logger.exception("session_get_failed", user_id=user_id, session_id=session_id, error=str(e))
            raise StateError("Failed to load session", details={"session_id": session_id}) from e

        history = session.to_history_format()
        slots = session.state.get("entities", {})

        context = build_context(
            message,
            history,
            last_n_messages=5,
            include_slots=True,
            slots=slots,
        )
        logger.debug("context_built", history_len=len(history), slots_count=len(slots))

        # Orchestrator expects current_state as a single dict (intent, entities, etc.)
        current_state = dict(session.state)
        current_state["history"] = history

        try:
            result: OrchestratorResult = await self.orchestrator.handle(
                user_id=user_id,
                session_id=session_id,
                message=message,
                context=context,
                current_state=current_state,
            )
        except Exception as e:
            logger.exception(
                "orchestrator_failed",
                user_id=user_id,
                session_id=session_id,
                error=str(e),
            )
            raise ConversationError(
                "Failed to process message",
                details={"session_id": session_id, "error": str(e)},
            ) from e

        try:
            await self.session_manager.append_event(user_id, session_id, "user", message)
            await self.session_manager.append_event(user_id, session_id, "assistant", result.reply)
            if result.state:
                await self.session_manager.update_state(user_id, session_id, result.state)
        except Exception as e:
            logger.exception(
                "state_update_failed",
                user_id=user_id,
                session_id=session_id,
                error=str(e),
            )
            raise StateError("Failed to save conversation state", details={"session_id": session_id}) from e

        logger.info(
            "conversation_complete",
            user_id=user_id,
            session_id=session_id,
            intent=result.intent,
            missing_slots=result.missing_slots,
        )

        return ConversationResponse(
            reply=result.reply,
            intent=result.intent,
            entities=result.entities,
            missing_slots=result.missing_slots,
            state=result.state,
        )
