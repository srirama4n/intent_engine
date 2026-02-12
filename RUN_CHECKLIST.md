# Intent Engine – What You Need to Run It

## Redis and MongoDB – mandatory?

**No. Neither Redis nor MongoDB is mandatory.**

- **Without Redis:** Session/dialogue state is kept in memory (per process). It’s lost on restart and not shared across instances.
- **Without MongoDB:** Dialogue config (intents, slots, prompts) and adapters use **built-in defaults**. Long-term state persistence is skipped.

You can run the app with only Python, `pip install -r requirements.txt`, a spaCy model, and `uvicorn`. Use Redis and/or MongoDB when you need persistent or shared state and DB-driven config.

---

## 1. Python

- **Python 3.10+** (3.11 or 3.12 recommended)

Check:
```bash
python --version
```

---

## 2. Virtual environment (recommended)

```bash
cd intent_engine
python -m venv .venv
source .venv/bin/activate   # macOS/Linux
# or:  .venv\Scripts\activate   # Windows
```

---

## 3. Python dependencies

```bash
pip install -r requirements.txt
```

**From requirements.txt:**

| Package | Purpose |
|---------|---------|
| fastapi, uvicorn | API server |
| pydantic, pydantic-settings | Validation & config |
| redis | Session state (optional: app works with in-memory fallback) |
| pymongo | MongoDB + dialogue_config + adapters (optional: app uses built-in defaults if unavailable) |
| spacy | NLP / entity extraction |
| httpx | HTTP client (adapters, optional) |
| structlog | Logging |
| scikit-learn | Intent ML (optional, not used by default) |

---

## 4. spaCy language model (for NER / entities)

At least one English model. Without it, entity extraction falls back to regex only.

**Option A – Small (recommended for first run):**
```bash
python -m spacy download en_core_web_sm
```

**Option B – Transformer (better quality, ~500MB):**
```bash
python -m spacy download en_core_web_trf
```

---

## 5. Environment variables

Create a `.env` from the example:

```bash
cp .env.example .env
```

**Minimum to run (no Redis/Mongo):**

- Nothing required. Defaults let the app start with in-memory state and built-in dialogue config.

**To use Redis (session state):**

| Variable | Example | Purpose |
|----------|---------|---------|
| REDIS_URL | `redis://localhost:6379/0` | Session/dialogue state |

**To use MongoDB (dialogue config + adapters + long-term state):**

| Variable | Example | Purpose |
|----------|---------|---------|
| MONGODB_URL | `mongodb://localhost:27017` | MongoDB connection |
| MONGODB_DB | `intent_db` | Database name |
| DIALOGUE_CONFIG_COLLECTION | `dialogue_config` | Intents, slots, patterns (optional: built-in defaults if missing) |
| ADAPTERS_COLLECTION | `adapters` | Integration adapters (optional: empty list if missing) |

**Optional:**

| Variable | Example | Purpose |
|----------|---------|---------|
| LOG_LEVEL | `INFO` or `DEBUG` | Log level |
| JSON_LOGS | `true` / `false` | Structured JSON logs |
| API_HOST | `0.0.0.0` | Bind address |
| API_PORT | `8000` | Port |

---

## 6. External services (optional)

| Service | Required? | Used for |
|---------|-----------|----------|
| **Redis** | No | Session state; in-memory fallback if not set |
| **MongoDB** | No | Dialogue config, adapters, long-term state; built-in defaults if not set |

If you use them, have Redis and/or MongoDB running and point `REDIS_URL` / `MONGODB_URL` in `.env` to them.

---

## 7. Seed data (only if using MongoDB)

If MongoDB is configured and you want DB-driven config instead of built-in defaults:

**Dialogue config (intents, slots, prompts, regex):**
```bash
python scripts/seed_dialogue_config.py
```

**Adapters (banking + payment stub):**
```bash
python scripts/seed_adapters.py
```

---

## 8. Start the API

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API: **http://localhost:8000**
- Docs: **http://localhost:8000/docs**
- Health: **http://localhost:8000/health**

---

## Quick “minimal” run (no Redis, no MongoDB)

1. `python -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. `python -m spacy download en_core_web_sm`
4. `uvicorn app.main:app --reload --port 8000`

Uses in-memory state and built-in dialogue/adapters. No `.env` required.

---

## Full run (Redis + MongoDB)

1. Install Python deps and spaCy model (as above).
2. Start **Redis** (e.g. `redis-server` or Docker).
3. Start **MongoDB** (e.g. `mongod` or Docker).
4. `cp .env.example .env` and set `REDIS_URL`, `MONGODB_URL`, `MONGODB_DB`.
5. `python scripts/seed_dialogue_config.py`
6. `python scripts/seed_adapters.py`
7. `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`

---

## Summary checklist

- [ ] Python 3.10+
- [ ] Virtual env created and activated
- [ ] `pip install -r requirements.txt`
- [ ] spaCy model: `en_core_web_sm` or `en_core_web_trf`
- [ ] (Optional) `.env` with REDIS_URL / MONGODB_* if using Redis/Mongo
- [ ] (Optional) Redis running
- [ ] (Optional) MongoDB running + seed scripts
- [ ] `uvicorn app.main:app --reload --port 8000`
