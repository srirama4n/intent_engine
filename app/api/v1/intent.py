"""Intent classification API."""
from fastapi import APIRouter, Depends

from app.schemas import IntentRequest, IntentResponse
from app.core.dependencies import get_intent_classifier_dep

router = APIRouter()


@router.post("", response_model=IntentResponse)
async def classify_intent(
    payload: IntentRequest,
    classifier=Depends(get_intent_classifier_dep),
):
    """Classify intent from text. Optional context can improve accuracy."""
    intent, confidence = classifier.classify(payload.text, payload.context)
    return IntentResponse(intent=intent, confidence=confidence)
