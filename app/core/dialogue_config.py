"""
Dialogue config loaded from MongoDB (Dialogflow CX style).
Stores: intent_rules, required_slots, label_to_slot, regex_patterns, slot_prompts, fulfill_messages.
Falls back to built-in defaults when collection is empty or unavailable.
In-memory cache with TTL to avoid MongoDB round-trip on every request.
"""
import re
import time
from typing import Any

from config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# In-memory cache: key -> (value, expires_at). TTL in seconds.
_CONFIG_CACHE: dict[str, tuple[Any, float]] = {}
_CONFIG_CACHE_TTL = 60

# Built-in defaults (used when MongoDB has no config or is unavailable)
DEFAULT_INTENT_RULES = [
    {"pattern": r"\b(check|show|what is|what's)\s+(my\s+)?(balance|account balance)\b", "intent": "check_balance", "priority": 1},
    {"pattern": r"\b(balance|how much)\s+(do i have|in my account)\b", "intent": "check_balance", "priority": 1},
    {"pattern": r"\b(transfer|send|pay)\s+(money|\d+)\s+(to|dollars to)\b", "intent": "transfer_money", "priority": 1},
    {"pattern": r"\btransfer\s+to\b", "intent": "transfer_money", "priority": 1},
    {"pattern": r"\b(pay\s+my\s+bill|pay\s+bill|pay\s+\w+\s+bill)\b", "intent": "pay_bill", "priority": 1},
    {"pattern": r"\b(view|show|see)\s+(my\s+)?(transactions|history|statement)\b", "intent": "view_transactions", "priority": 1},
    {"pattern": r"\b(recent|last)\s+transactions\b", "intent": "view_transactions", "priority": 1},
    {"pattern": r"\b(block|disable|cancel)\s+(my\s+)?(card|debit card)\b", "intent": "block_card", "priority": 1},
    {"pattern": r"\bcard\s+lost\b", "intent": "block_card", "priority": 1},
    {"pattern": r"\b(hello|hi|hey)\b", "intent": "greeting", "priority": 1},
    {"pattern": r"\b(thanks|thank you|bye)\b", "intent": "goodbye", "priority": 1},
]
DEFAULT_REQUIRED_SLOTS = {
    "check_balance": [],
    "transfer_money": ["amount", "recipient"],
    "pay_bill": ["payee", "amount"],
    "view_transactions": [],
    "block_card": ["card_last_four"],
}
DEFAULT_LABEL_TO_SLOT = {
    "PERSON": "recipient", "ORG": "payee", "GPE": "payee", "MONEY": "amount", "CARDINAL": "amount",
    "DATE": "date", "TIME": "date", "ACCOUNT_NUMBER": "account_ref", "TRANSFER_TO": "recipient",
    "MONEY_AMOUNT": "amount", "amount_dollars": "amount", "amount_plain": "amount",
    "account_ref": "account_ref", "date_tomorrow": "date", "date_relative": "date",
}
DEFAULT_REGEX_PATTERNS = [
    {"name": "amount_dollars", "regex": r"\$?\s*(\d+(?:,\d{3})*(?:\.\d{2})?)\s*(?:dollars?|usd|USD)?", "slot_name": "amount"},
    {"name": "amount_plain", "regex": r"\b(?:transfer|send|pay)\s+(\d+(?:,\d{3})*(?:\.\d{2})?)\b", "slot_name": "amount"},
    {"name": "account_ref", "regex": r"\b(?:account\s+)?(\d{8,12})\b", "slot_name": "account_ref"},
    {"name": "date_tomorrow", "regex": r"\b(tomorrow|today|yesterday)\b", "slot_name": "date"},
    {"name": "date_relative", "regex": r"\b(last\s+week|this\s+month|past\s+\d+\s+days)\b", "slot_name": "date"},
]
# spaCy Matcher: list of { "id": label, "patterns": [ [token_spec, ...], ... ] }. Token specs are Matcher attribute dicts (LOWER, IS_DIGIT, ENT_TYPE, LIKE_NUM, etc.).
DEFAULT_MATCHER_PATTERNS = [
    {
        "id": "ACCOUNT_NUMBER",
        "patterns": [
            [{"LOWER": "account"}, {"LOWER": "number"}, {"IS_DIGIT": True}],
            [{"LOWER": "account"}, {"IS_DIGIT": True}],
        ],
    },
    {
        "id": "TRANSFER_TO",
        "patterns": [
            [{"LOWER": "to"}, {"ENT_TYPE": "PERSON"}],
            [{"LOWER": "to"}, {"ENT_TYPE": "ORG"}],
        ],
    },
    {
        "id": "MONEY_AMOUNT",
        "patterns": [
            [{"LIKE_NUM": True}, {"LOWER": {"IN": ["dollars", "dollar", "usd"]}}],
        ],
    },
]
DEFAULT_SLOT_PROMPTS = {
    "account_type": "Which account would you like to check? (e.g. checking, savings)",
    "amount": "How much would you like to transfer or pay?",
    "recipient": "Who would you like to send money to?",
    "payee": "Which bill or payee would you like to pay?",
    "card_last_four": "Please provide the last four digits of the card you want to block.",
}
DEFAULT_FULFILL_MESSAGES = {
    "check_balance": "Checking balance for {account_type}. One moment...",
    "transfer_money": "I'll transfer {amount} to {recipient}. Please confirm to complete the transfer.",
    "pay_bill": "Paying {amount} to {payee}. Please confirm to complete the payment.",
    "view_transactions": "Fetching your recent transactions. One moment...",
    "block_card": "Blocking card ending in {card_last_four}. You will receive a confirmation shortly.",
    "greeting": "Hello! How can I help you with your banking today? You can check your balance, transfer money, pay a bill, view transactions, or block a card.",
    "goodbye": "Goodbye! Thank you for banking with us.",
    "unknown": "I'm not sure how to help with that. You can check your balance, transfer money, pay a bill, view transactions, or block a card.",
}


def _get_collection():
    """Return MongoDB collection for dialogue config. None if unavailable."""
    try:
        from pymongo import MongoClient
        client = MongoClient(settings.mongodb_url)
        db = client[settings.mongodb_db]
        return db[settings.dialogue_config_collection]
    except Exception as e:
        logger.warning("dialogue_config_mongo_unavailable", error=str(e))
        return None


def _get_config_value(key: str) -> Any | None:
    """Fetch one config document by config_key. Cached in memory for CONFIG_CACHE_TTL seconds."""
    now = time.monotonic()
    if key in _CONFIG_CACHE:
        val, expires = _CONFIG_CACHE[key]
        if now < expires:
            return val
        del _CONFIG_CACHE[key]
    coll = _get_collection()
    if coll is None:
        return None
    try:
        doc = coll.find_one({"config_key": key})
        if doc and "config_value" in doc:
            val = doc["config_value"]
            _CONFIG_CACHE[key] = (val, now + _CONFIG_CACHE_TTL)
            return val
    except Exception as e:
        logger.warning("dialogue_config_fetch_failed", key=key, error=str(e))
    return None


def get_intent_rules() -> list[dict[str, Any]]:
    """List of { pattern, intent, priority }. Sorted by priority ascending (lower first)."""
    raw = _get_config_value("intent_rules")
    if raw and isinstance(raw, list):
        rules = [r for r in raw if isinstance(r, dict) and r.get("pattern") and r.get("intent")]
        rules.sort(key=lambda x: (x.get("priority") or 0, 0))
        return rules
    return DEFAULT_INTENT_RULES


def get_required_slots() -> dict[str, list[str]]:
    """Intent name -> list of required slot names."""
    raw = _get_config_value("required_slots")
    if raw and isinstance(raw, dict):
        return {k: (v if isinstance(v, list) else []) for k, v in raw.items()}
    return DEFAULT_REQUIRED_SLOTS.copy()


def get_label_to_slot() -> dict[str, str]:
    """NER label / matcher id / regex pattern name -> slot name."""
    raw = _get_config_value("label_to_slot")
    if raw and isinstance(raw, dict):
        return dict(raw)
    return DEFAULT_LABEL_TO_SLOT.copy()


def get_regex_patterns() -> list[dict[str, Any]]:
    """List of { name, regex, slot_name }. Used to build entity regex patterns."""
    raw = _get_config_value("regex_patterns")
    if raw and isinstance(raw, list):
        return [p for p in raw if isinstance(p, dict) and p.get("name") and p.get("regex")]
    return DEFAULT_REGEX_PATTERNS.copy()


def get_matcher_patterns() -> list[dict[str, Any]]:
    """List of { id: label, patterns: [[token_spec, ...], ...] } for spaCy Matcher. Cached like other config."""
    raw = _get_config_value("matcher_patterns")
    if raw and isinstance(raw, list):
        out = []
        for p in raw:
            if not isinstance(p, dict) or not p.get("id") or not isinstance(p.get("patterns"), list):
                continue
            out.append({"id": p["id"], "patterns": p["patterns"]})
        if out:
            return out
    return [item.copy() for item in DEFAULT_MATCHER_PATTERNS]


def get_slot_prompts() -> dict[str, str]:
    """Slot name -> prompt string for slot filling."""
    raw = _get_config_value("slot_prompts")
    if raw and isinstance(raw, dict):
        return dict(raw)
    return DEFAULT_SLOT_PROMPTS.copy()


def get_fulfill_messages() -> dict[str, str]:
    """Intent -> message template (with {slot} placeholders)."""
    raw = _get_config_value("fulfill_messages")
    if raw and isinstance(raw, dict):
        return dict(raw)
    return DEFAULT_FULFILL_MESSAGES.copy()


def refresh_config() -> None:
    """Clear in-memory cache so next get_* re-reads from MongoDB. Also invalidates entity matcher cache."""
    _CONFIG_CACHE.clear()
    try:
        from app.nlp import entity_extraction
        entity_extraction._matcher = None  # type: ignore[attr-defined]
    except Exception:
        pass
