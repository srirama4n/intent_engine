"""
Generic adapter registry: load adapter definitions from MongoDB and execute operations.
Adapters are DB-driven: each has adapter_id, name, and operations with handler_type "stub" or "http".
"""
from typing import Any

import httpx
from config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _get_adapters_collection():
    """Return MongoDB collection for adapters. None if unavailable."""
    try:
        from pymongo import MongoClient
        client = MongoClient(settings.mongodb_url)
        db = client[settings.mongodb_db]
        return db[settings.adapters_collection]
    except Exception as e:
        logger.warning("adapters_mongo_unavailable", error=str(e))
        return None


def get_adapters() -> list[dict[str, Any]]:
    """List all enabled adapters (adapter_id, name, operations)."""
    coll = _get_adapters_collection()
    if coll is None:
        return []
    try:
        cursor = coll.find({"enabled": True}).project({"adapter_id": 1, "name": 1, "operations": 1, "_id": 0})
        return list(cursor)
    except Exception as e:
        logger.warning("adapters_fetch_failed", error=str(e))
        return []


def get_adapter(adapter_id: str) -> dict[str, Any] | None:
    """Get one adapter by adapter_id."""
    coll = _get_adapters_collection()
    if coll is None:
        return None
    try:
        doc = coll.find_one({"adapter_id": adapter_id, "enabled": True})
        if doc:
            doc.pop("_id", None)
        return doc
    except Exception as e:
        logger.warning("adapter_fetch_failed", adapter_id=adapter_id, error=str(e))
        return None


def _find_operation(adapter: dict[str, Any], operation_id: str) -> dict[str, Any] | None:
    for op in adapter.get("operations") or []:
        if op.get("operation_id") == operation_id:
            return op
    return None


async def execute(
    adapter_id: str,
    operation_id: str,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Execute an operation for an adapter. Params are passed by key (param_keys in DB).
    Returns result dict; on error returns {"error": message, "success": False}.
    """
    params = params or {}
    adapter = get_adapter(adapter_id)
    if not adapter:
        logger.warning("adapter_not_found", adapter_id=adapter_id)
        return {"success": False, "error": f"Adapter not found: {adapter_id}"}

    op = _find_operation(adapter, operation_id)
    if not op:
        logger.warning("operation_not_found", adapter_id=adapter_id, operation_id=operation_id)
        return {"success": False, "error": f"Operation not found: {operation_id}"}

    handler_type = (op.get("handler_type") or "stub").lower()
    param_keys = op.get("param_keys") or []
    payload = {k: params.get(k) for k in param_keys if k in params}

    if handler_type == "stub":
        stub = op.get("stub_response")
        if isinstance(stub, dict):
            return {"success": True, **stub}
        return {"success": True, "result": stub}

    if handler_type == "http":
        url = op.get("http_url")
        if not url:
            return {"success": False, "error": "http_url missing for http handler"}
        method = (op.get("http_method") or "POST").upper()
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                if method == "GET":
                    r = await client.get(url, params=payload)
                else:
                    r = await client.request(method, url, json=payload)
                r.raise_for_status()
                out = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"body": r.text}
                return {"success": True, **out}
        except Exception as e:
            logger.exception("adapter_http_error", adapter_id=adapter_id, operation_id=operation_id, url=url, error=str(e))
            return {"success": False, "error": str(e)}

    return {"success": False, "error": f"Unknown handler_type: {handler_type}"}
