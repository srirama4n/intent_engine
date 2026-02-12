"""Conversation API: single-turn dialogue with state and orchestration."""
from fastapi import APIRouter, Depends

from app.schemas import ConversationRequest, ConversationResponse
from app.core.dependencies import ConversationServiceDep

router = APIRouter()


@router.post("", response_model=ConversationResponse)
async def conversation(payload: ConversationRequest, service: ConversationServiceDep):
    return await service.process(payload)
