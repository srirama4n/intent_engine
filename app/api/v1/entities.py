"""Entity extraction API: NER, matcher, regex."""
from fastapi import APIRouter, Depends

from app.schemas import EntityRequest, EntityResponse
from app.core.dependencies import get_entity_extractor_dep

router = APIRouter()


@router.post("", response_model=EntityResponse)
async def extract_entities(
    payload: EntityRequest,
    extractor=Depends(get_entity_extractor_dep),
):
    """Extract entities from text (NER, rule matcher, regex)."""
    result = extractor.process(payload.text)
    return EntityResponse(
        entities=[{"text": t, "label": l} for t, l in result["entities"]],
        matched=[{"text": t, "pattern_id": pid} for t, pid in result["matched"]],
        regex=result.get("regex", {}),
    )
