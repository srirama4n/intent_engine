"""
Generic integration adapters loaded from MongoDB.
Adapters are defined in the `adapters` collection; operations use handler_type "stub" or "http".
Use get_adapters(), get_adapter(adapter_id), and await execute(adapter_id, operation_id, params).
"""
from app.integration.adapter_registry import (
    get_adapters,
    get_adapter,
    execute,
)

__all__ = ["get_adapters", "get_adapter", "execute"]
