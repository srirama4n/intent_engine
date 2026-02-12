"""FastAPI dependency injection for modular services."""
from typing import Annotated

from fastapi import Depends

from app.state import StateManager, get_state_manager
from app.orchestrator import DialogueOrchestrator
from app.intent import get_intent_classifier
from app.nlp import get_entity_extractor
from app.conversation.service import ConversationService


def get_orchestrator() -> DialogueOrchestrator:
    """Return the dialogue orchestrator (uses shared intent/NLP singletons)."""
    return DialogueOrchestrator()


def get_conversation_service(
    state: Annotated[StateManager, Depends(get_state_manager)],
    orchestrator: Annotated[DialogueOrchestrator, Depends(get_orchestrator)],
) -> ConversationService:
    """Return conversation service with injected state manager and orchestrator."""
    return ConversationService(state_manager=state, orchestrator=orchestrator)


def get_intent_classifier_dep():
    """Dependency: intent classifier."""
    from app.intent import get_intent_classifier
    return get_intent_classifier()


def get_entity_extractor_dep():
    """Dependency: entity extractor."""
    from app.nlp import get_entity_extractor
    return get_entity_extractor()


# Type aliases for use in route signatures
StateManagerDep = Annotated[StateManager, Depends(get_state_manager)]
ConversationServiceDep = Annotated[ConversationService, Depends(get_conversation_service)]
