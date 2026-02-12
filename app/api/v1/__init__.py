"""V1 API: conversation, intent, entities."""
from fastapi import APIRouter

from app.api.v1 import conversation, entities, intent

router = APIRouter(prefix="/v1", tags=["v1"])
router.include_router(conversation.router, prefix="/conversation", tags=["conversation"])
router.include_router(intent.router, prefix="/intent", tags=["intent"])
router.include_router(entities.router, prefix="/entities", tags=["entities"])
