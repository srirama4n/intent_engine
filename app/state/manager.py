"""Session/state: Redis for session store + user state, MongoDB for long-term. Session = state (key-value) + events (history)."""
import json
from datetime import datetime, timezone
from typing import Any

from config import settings
from app.core.logging import get_logger
from app.core.exceptions import StateError
from app.state.session import Session, Event

logger = get_logger(__name__)

# In-memory fallback when Redis/DB not configured (dev)
_fallback_sessions: dict[str, dict[str, Any]] = {}
_fallback_user_state: dict[str, dict[str, Any]] = {}

USER_PREFIX = "user:"
MAX_EVENTS = 50


def _session_key(user_id: str, session_id: str) -> str:
    return f"session:{user_id}:{session_id}"


def _user_state_key(user_id: str) -> str:
    return f"user:{user_id}:state"


class SessionManager:
    """
    Session = state (key-value, optional user:/app: scope) + events (append-only history).
    Redis: hot path. MongoDB: long-term snapshots.
    """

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

    def _load_session_blob(self, user_id: str, session_id: str) -> dict[str, Any] | None:
        key = _session_key(user_id, session_id)
        if self._redis:
            try:
                raw = self._redis.get(key)
                if raw:
                    return json.loads(raw)
            except (json.JSONDecodeError, Exception) as e:
                logger.warning("state_load_session_error", key=key, error=str(e))
        return _fallback_sessions.get(key)

    def _save_session_blob(self, user_id: str, session_id: str, blob: dict[str, Any], ttl_seconds: int = 3600) -> None:
        key = _session_key(user_id, session_id)
        try:
            payload = json.dumps(blob)
        except (TypeError, ValueError) as e:
            raise StateError("Session blob is not JSON-serializable", details={"error": str(e)}) from e
        if self._redis:
            try:
                self._redis.setex(key, ttl_seconds, payload)
                return
            except Exception as e:
                logger.warning("state_save_session_error", key=key, error=str(e))
        _fallback_sessions[key] = blob

    def _load_user_state(self, user_id: str) -> dict[str, Any]:
        """Load user-scoped state (keys stored without user: prefix). Returns dict with user: prefix for merge."""
        ukey = _user_state_key(user_id)
        if self._redis:
            try:
                raw = self._redis.get(ukey)
                if raw:
                    data = json.loads(raw)
                    return {f"{USER_PREFIX}{k}": v for k, v in data.items()}
            except (json.JSONDecodeError, Exception) as e:
                logger.warning("state_load_user_error", user_id=user_id, error=str(e))
        plain = _fallback_user_state.get(user_id, {})
        return {f"{USER_PREFIX}{k}": v for k, v in plain.items()}

    def _save_user_state(self, user_id: str, prefixed: dict[str, Any], ttl_seconds: int = 86400 * 30) -> None:
        """Save only keys that start with user: (stored without prefix)."""
        to_save = {k[len(USER_PREFIX):]: v for k, v in prefixed.items() if k.startswith(USER_PREFIX)}
        if not to_save:
            return
        ukey = _user_state_key(user_id)
        if self._redis:
            try:
                self._redis.setex(ukey, ttl_seconds, json.dumps(to_save))
                return
            except Exception as e:
                logger.warning("state_save_user_error", user_id=user_id, error=str(e))
        _fallback_user_state[user_id] = to_save

    async def get_session(self, user_id: str, session_id: str) -> Session:
        """Get session: merged state (session + user-scoped) and events (history)."""
        blob = self._load_session_blob(user_id, session_id)
        state = dict(blob.get("state", {})) if blob else {}
        raw_events = blob.get("events", []) if blob else []
        events = [
            Event(role=e.get("role", "user"), message=e.get("message", ""))
            for e in raw_events
        ]
        user_state = self._load_user_state(user_id)
        state.update(user_state)
        return Session(user_id=user_id, session_id=session_id, state=state, events=events)

    async def update_state(self, user_id: str, session_id: str, state_delta: dict[str, Any], ttl_seconds: int = 3600) -> None:
        """Merge state_delta into session state. user:-prefixed keys are stored in user-level store."""
        session_only = {k: v for k, v in state_delta.items() if not k.startswith(USER_PREFIX)}
        user_only = {k: v for k, v in state_delta.items() if k.startswith(USER_PREFIX)}
        blob = self._load_session_blob(user_id, session_id) or {"state": {}, "events": []}
        blob.setdefault("state", {})
        blob["state"].update(session_only)
        self._save_session_blob(user_id, session_id, blob, ttl_seconds)
        if user_only:
            current_user = self._load_user_state(user_id)
            current_user.update(user_only)
            self._save_user_state(user_id, current_user)
        logger.debug("state_updated", user_id=user_id, session_id=session_id)

    async def append_event(self, user_id: str, session_id: str, role: str, message: str, max_events: int = MAX_EVENTS, ttl_seconds: int = 3600) -> None:
        """Append one turn to conversation history (events)."""
        blob = self._load_session_blob(user_id, session_id) or {"state": {}, "events": []}
        blob.setdefault("events", [])
        blob["events"].append({"role": role, "message": message})
        blob["events"] = blob["events"][-max_events:]
        self._save_session_blob(user_id, session_id, blob, ttl_seconds)
        logger.debug("event_appended", user_id=user_id, session_id=session_id, role=role)

    async def persist_long_term(self, user_id: str, session_id: str, session: Session | None = None) -> None:
        """Persist session (state + events) to MongoDB. Pass session to avoid extra read."""
        if not self._mongo_available or self._mongo_coll is None:
            return
        if session is None:
            session = await self.get_session(user_id, session_id)
        try:
            now = datetime.now(timezone.utc)
            doc = {
                "user_id": user_id,
                "session_id": session_id,
                "state": session.state,
                "events": [{"role": e.role, "message": e.message} for e in session.events],
                "updated_at": now,
            }
            self._mongo_coll.update_one(
                {"user_id": user_id, "session_id": session_id},
                {"$set": doc, "$setOnInsert": {"created_at": now}},
                upsert=True,
            )
            logger.debug("state_persist_mongo", user_id=user_id, session_id=session_id)
        except Exception as e:
            logger.warning("state_persist_mongo_error", user_id=user_id, session_id=session_id, error=str(e))

    async def delete_session(self, user_id: str, session_id: str) -> None:
        """Remove session from Redis and MongoDB. User-level state (user:*) is not deleted."""
        key = _session_key(user_id, session_id)
        if self._redis:
            try:
                self._redis.delete(key)
                logger.debug("session_deleted_redis", user_id=user_id, session_id=session_id)
            except Exception as e:
                logger.warning("session_delete_redis_error", key=key, error=str(e))
        _fallback_sessions.pop(key, None)
        if self._mongo_available and self._mongo_coll is not None:
            try:
                result = self._mongo_coll.delete_one({"user_id": user_id, "session_id": session_id})
                if result.deleted_count:
                    logger.debug("session_deleted_mongo", user_id=user_id, session_id=session_id)
            except Exception as e:
                logger.warning("session_delete_mongo_error", user_id=user_id, session_id=session_id, error=str(e))

    # ---- Backward compatibility: blob-style get_state / set_state / append_history ----

    async def get_state(self, user_id: str, session_id: str) -> dict[str, Any] | None:
        """Return state blob compatible with old API: state dict + history list (from events)."""
        session = await self.get_session(user_id, session_id)
        out = dict(session.state)
        out["history"] = session.to_history_format()
        return out if (out.get("history") or any(k != "history" for k in out)) else None

    async def set_state(self, user_id: str, session_id: str, state: dict[str, Any], ttl_seconds: int = 3600) -> None:
        """Replace session state; history is preserved from events (do not pass history in state)."""
        state = dict(state)
        history = state.pop("history", None)
        blob = self._load_session_blob(user_id, session_id) or {"state": {}, "events": []}
        blob["state"] = {k: v for k, v in state.items() if not k.startswith(USER_PREFIX)}
        if history is not None:
            blob["events"] = [{"role": t.get("role", "user"), "message": t.get("message", "")} for t in history][-MAX_EVENTS:]
        self._save_session_blob(user_id, session_id, blob, ttl_seconds)
        user_keys = {k: v for k, v in state.items() if k.startswith(USER_PREFIX)}
        if user_keys:
            current = self._load_user_state(user_id)
            current.update(user_keys)
            self._save_user_state(user_id, current)

    async def append_history(self, user_id: str, session_id: str, role: str, message: str, max_entries: int = MAX_EVENTS) -> None:
        """Append one turn to history (events). Backward-compat name for append_event."""
        await self.append_event(user_id, session_id, role, message, max_events=max_entries)


# Alias for backward compatibility
StateManager = SessionManager

_session_manager: SessionManager | None = None


def get_state_manager() -> SessionManager:
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager


def get_session_manager() -> SessionManager:
    return get_state_manager()
