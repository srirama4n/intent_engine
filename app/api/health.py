"""Health and root routes."""
from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    return {"status": "ok", "service": "intent-engine"}


@router.get("/")
async def root():
    return {"service": "Intent Engine", "docs": "/docs"}
