# Intent Engine – API & Dialogue System

Enterprise-grade intent and dialogue engine with API, conversation handling, state management, NLP (spaCy), and business integration.

## Architecture

| Component | Responsibility |
|-----------|----------------|
| **API** | Logging, request validation |
| **Conversation Service** | Session ID, user ID, request normalization |
| **State & Context Manager** | Redis (session) + MongoDB (long-term); conversation history, slots, dialogue state |
| **Context Builder** | Builds structured context (history + slots) before NLP |
| **NLP Service** | spaCy NER, rule-based matcher, entity extraction |
| **Intent Classification** | Custom classifier (spaCy textcat or separate ML) |
| **Dialogue Orchestrator** | Slot filling, follow-ups, context switching |
| **Business Integration** | Generic adapters loaded from MongoDB (stub or HTTP) |

## Quick start

```bash
# Create venv and install
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt

# Download spaCy model (transformer-based, ~500MB)
python -m spacy download en_core_web_trf

# Optional: use smaller model for dev
# python -m spacy download en_core_web_sm

# Copy env and run
cp .env.example .env
# Edit .env with your Redis/MongoDB URLs

# Start API
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## API

- **POST /v1/conversation** – Full dialogue turn. Body: `{"user_id", "session_id", "message"}`. Returns reply, intent, entities, missing_slots, state.
- **POST /v1/intent** – Intent classification only. Body: `{"text": "...", "context": "..."}` (context optional). Returns `{"intent", "confidence"}`.
- **POST /v1/entities** – Entity identification only. Body: `{"text": "..."}`. Returns `{"entities": [{text, label}], "matched": [{text, pattern_id}], "regex": {...}}`.
- **GET /health** – Health check.

## Dialogue config (MongoDB, Dialogflow CX style)

Intent rules, required slots, entity→slot mappings, regex patterns, slot prompts, and fulfillment messages are stored in MongoDB instead of hardcoded. Collection: `dialogue_config` (override with `DIALOGUE_CONFIG_COLLECTION`).

Each document: `{ "config_key": "<key>", "config_value": <value> }`.

| config_key       | config_value description                                      |
|------------------|----------------------------------------------------------------|
| `intent_rules`   | List of `{ "pattern": "regex", "intent": "name", "priority": 1 }` |
| `required_slots` | Object: intent name → list of slot names                       |
| `label_to_slot`  | Object: NER label / matcher id / regex name → slot name        |
| `regex_patterns`| List of `{ "name": "id", "regex": "pattern", "slot_name": "..." }` |
| `slot_prompts`   | Object: slot name → prompt string for slot filling            |
| `fulfill_messages` | Object: intent → message template with `{slot}` placeholders |

If the collection is empty or MongoDB is unavailable, built-in banking defaults are used.

**Seed the collection with defaults:**

```bash
python scripts/seed_dialogue_config.py
```

Edit documents in `dialogue_config` to change intents, slots, or prompts without code changes.

## Adapters (MongoDB)

Integration adapters are generic and loaded from the `adapters` collection. Each document defines an adapter and its operations:

- **adapter_id**: unique id (e.g. `banking_service`, `payment_gateway`)
- **name**: display name
- **enabled**: boolean
- **operations**: list of `{ operation_id, name, param_keys, handler_type, ... }`
  - **handler_type** `stub`: use `stub_response` as the result
  - **handler_type** `http`: call `http_url` with `http_method` (e.g. POST), passing params as JSON body

Example: `get_adapters()` lists adapters; `get_adapter("banking_service")` returns one; `await execute("banking_service", "transfer", {"amount": "100", "recipient": "John"})` runs the operation.

**Seed default adapters (banking + payment stub):**

```bash
python scripts/seed_adapters.py
```

Add or edit documents in `adapters` to define new integrations without code changes.

## Environment

See `.env.example` for `REDIS_URL`, `MONGODB_URL`, `MONGODB_DB`, `DIALOGUE_CONFIG_COLLECTION`, and `ADAPTERS_COLLECTION`.
