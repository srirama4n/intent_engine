"""Business Integration Layer: generic adapters loaded from MongoDB."""

from app.integration.adapters import get_adapters, get_adapter, execute

__all__ = ["get_adapters", "get_adapter", "execute"]
