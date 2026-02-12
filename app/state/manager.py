"""State manager: Redis for fast session store, MongoDB for long-term storage."""
import json
from datetime import datetime, timezone
from typing import Any

from config import settings
from app.core.logging import get_logger
from app.core.exceptions import StateError

logger = get_logger(__name__)

# In-memory fallback when Redis/DB not configured (dev)
_fallback_store: dict[str, dict[str, Any]] = {}


class StateManager:
    """Stores conversation history, extracted slots, dialogue state, pending actions."""

    def __init__(self):
        self._redis = None
        self._mongo_available = False
        self._mongo_coll = None
        self._init_redis()
        self._init_mongo()

    def _init_redis(self) -> None:
        try:
            import redis
            self._redis = redis.from_url(settings.redis_url, decode_responses=True)
            self._redis.ping()
            logger.info("state_redis_connected", url=settings.redis_url.split("@")[-1] if "@" in settings.redis_url else "local")
        except Exception as e:
            self._redis = None
            logger.warning("state_redis_unavailable", error=str(e), fallback="in_memory")

    def _init_mongo(self) -> None:
        try:
            from pymongo import MongoClient
            client = MongoClient(settings.mongodb_url)
            client.admin.command("ping")
            db = client[settings.mongodb_db]
            self._mongo_coll = db.conversation_snapshots
            self._mongo_available = True
            logger.info("state_mongo_connected", db=settings.mongodb_db)
        except Exception as e:
            self._mongo_coll = None
            self._mongo_available = False
            logger.warning("state_mongo_unavailable", error=str(e), fallback="skip_long_term")

    def _session_key(self, user_id: str, session_id: str) -> str:
        return f"session:{user_id}:{session_id}"

    async def get_state(self, user_id: str, session_id: str) -> dict[str, Any] | None:
        """Get dialogue state (intent, entities, missing_slots, history)."""
        key = self._session_key(user_id, session_id)
        if self._redis:
            try:
                raw = self._redis.get(key)
                if raw:
                    state = json.loads(raw)
                    logger.debug("state_get_redis", user_id=user_id, session_id=session_id, has_history=bool((state or {}).get("history")))
                    return state
            except json.JSONDecodeError as e:
                logger.warning("state_get_json_error", key=key, error=str(e))
                return _fallback_store.get(key)
            except Exception as e:
                logger.warning("state_get_redis_error", key=key, error=str(e))
                return _fallback_store.get(key)
        return _fallback_store.get(key)

    async def set_state(self, user_id: str, session_id: str, state: dict[str, Any], ttl_seconds: int = 3600) -> None:
        """Set dialogue state. Example state: intent, entities, missing_slots, pending_actions."""
        key = self._session_key(user_id, session_id)
        try:
            payload = json.dumps(state)
        except (TypeError, ValueError) as e:
            logger.error("state_set_serialize_error", user_id=user_id, session_id=session_id, error=str(e))
            raise StateError("State is not JSON-serializable", details={"error": str(e)}) from e

        if self._redis:
            try:
                self._redis.setex(key, ttl_seconds, payload)
                logger.debug("state_set_redis", user_id=user_id, session_id=session_id)
                return
            except Exception as e:
                logger.warning("state_set_redis_error", key=key, error=str(e))
        _fallback_store[key] = state

    async def append_history(self, user_id: str, session_id: str, role: str, message: str, max_entries: int = 50) -> None:
        """Append one turn to conversation history."""
        state = await self.get_state(user_id, session_id) or {}
        history = state.get("history", [])
        history.append({"role": role, "message": message})
        state["history"] = history[-max_entries:]
        await self.set_state(user_id, session_id, state)

    async def persist_long_term(self, user_id: str, session_id: str, state: dict[str, Any]) -> None:
        """Persist to MongoDB for long-term storage."""
        if not self._mongo_available or self._mongo_coll is None:
            return
        try:
            now = datetime.now(timezone.utc)
            self._mongo_coll.update_one(
                {"user_id": user_id, "session_id": session_id},
                {
                    "$set": {"state": state, "updated_at": now},
                    "$setOnInsert": {"user_id": user_id, "session_id": session_id, "created_at": now},
                },
                upsert=True,
            )
            logger.debug("state_persist_mongo", user_id=user_id, session_id=session_id)
        except Exception as e:
            logger.warning("state_persist_mongo_error", user_id=user_id, session_id=session_id, error=str(e))


_state_manager: StateManager | None = None


def get_state_manager() -> StateManager:
    global _state_manager
    if _state_manager is None:
        _state_manager = StateManager()
    return _state_manager
