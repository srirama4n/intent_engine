"""
Seed the dialogue_config MongoDB collection with default banking config (Dialogflow CX style).
Run: python scripts/seed_dialogue_config.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient
from config import settings
from app.core.dialogue_config import (
    DEFAULT_INTENT_RULES,
    DEFAULT_REQUIRED_SLOTS,
    DEFAULT_LABEL_TO_SLOT,
    DEFAULT_REGEX_PATTERNS,
    DEFAULT_MATCHER_PATTERNS,
    DEFAULT_SLOT_PROMPTS,
    DEFAULT_FULFILL_MESSAGES,
)


def seed():
    client = MongoClient(settings.mongodb_url)
    db = client[settings.mongodb_db]
    coll = db[settings.dialogue_config_collection]

    docs = [
        {"config_key": "intent_rules", "config_value": DEFAULT_INTENT_RULES},
        {"config_key": "required_slots", "config_value": DEFAULT_REQUIRED_SLOTS},
        {"config_key": "label_to_slot", "config_value": DEFAULT_LABEL_TO_SLOT},
        {"config_key": "regex_patterns", "config_value": DEFAULT_REGEX_PATTERNS},
        {"config_key": "matcher_patterns", "config_value": DEFAULT_MATCHER_PATTERNS},
        {"config_key": "slot_prompts", "config_value": DEFAULT_SLOT_PROMPTS},
        {"config_key": "fulfill_messages", "config_value": DEFAULT_FULFILL_MESSAGES},
    ]
    for doc in docs:
        coll.update_one(
            {"config_key": doc["config_key"]},
            {"$set": doc},
            upsert=True,
        )
    print(f"Seeded {len(docs)} config keys into {settings.mongodb_db}.{settings.dialogue_config_collection}")


if __name__ == "__main__":
    seed()
