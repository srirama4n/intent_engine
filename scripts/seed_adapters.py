"""
Seed the `adapters` MongoDB collection with generic adapter definitions.
Run: python scripts/seed_adapters.py
Add or edit documents in the collection to define new adapters and operations.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pymongo import MongoClient
from config import settings


DEFAULT_ADAPTERS = [
    {
        "adapter_id": "banking_service",
        "name": "Banking Service",
        "enabled": True,
        "operations": [
            {
                "operation_id": "get_balance",
                "name": "Get Balance",
                "param_keys": ["account_type"],
                "handler_type": "stub",
                "stub_response": {"account": "checking", "balance": 1234.56, "currency": "USD"},
            },
            {
                "operation_id": "transfer",
                "name": "Transfer",
                "param_keys": ["amount", "recipient"],
                "handler_type": "stub",
                "stub_response": {"status": "completed", "message": "Transfer initiated"},
            },
            {
                "operation_id": "pay_bill",
                "name": "Pay Bill",
                "param_keys": ["payee", "amount"],
                "handler_type": "stub",
                "stub_response": {"status": "completed", "message": "Payment submitted"},
            },
            {
                "operation_id": "get_transactions",
                "name": "Get Transactions",
                "param_keys": ["account_type"],
                "handler_type": "stub",
                "stub_response": {"account": "checking", "transactions": []},
            },
            {
                "operation_id": "block_card",
                "name": "Block Card",
                "param_keys": ["card_last_four"],
                "handler_type": "stub",
                "stub_response": {"status": "blocked", "message": "Card blocked"},
            },
        ],
    },
    {
        "adapter_id": "payment_gateway",
        "name": "Payment Gateway",
        "enabled": True,
        "operations": [
            {
                "operation_id": "create_payment_intent",
                "name": "Create Payment Intent",
                "param_keys": ["amount_cents", "currency"],
                "handler_type": "stub",
                "stub_response": {"id": "pi_stub", "client_secret": "secret_stub", "status": "requires_payment_method"},
            },
            {
                "operation_id": "capture_payment",
                "name": "Capture Payment",
                "param_keys": ["payment_id"],
                "handler_type": "stub",
                "stub_response": {"status": "captured"},
            },
        ],
    },
]


def seed():
    client = MongoClient(settings.mongodb_url)
    db = client[settings.mongodb_db]
    coll = db[settings.adapters_collection]
    for adapter in DEFAULT_ADAPTERS:
        coll.update_one(
            {"adapter_id": adapter["adapter_id"]},
            {"$set": adapter},
            upsert=True,
        )
    print(f"Seeded {len(DEFAULT_ADAPTERS)} adapters into {settings.mongodb_db}.{settings.adapters_collection}")


if __name__ == "__main__":
    seed()
