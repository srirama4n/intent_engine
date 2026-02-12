# Why requests were slow – and what was fixed

## Root causes

1. **MongoDB on every request**  
   Each `/v1/conversation`, `/v1/intent`, or `/v1/entities` request was doing **multiple** `find_one` calls on the `dialogue_config` collection:
   - `intent_rules`, `label_to_slot`, `required_slots`, `slot_prompts`, `fulfill_messages`, `regex_patterns`  
   So every request paid the cost of 6+ MongoDB round-trips (when MongoDB was used).

2. **No caching of compiled rules**  
   Intent regexes and entity regex patterns were recompiled on every call instead of being cached.

3. **Blocking the event loop**  
   Sync work was running in the async path and blocking the event loop:
   - `classifier.classify()` (regex + possible I/O)
   - `entity_extractor.process()` (spaCy `nlp(text)` is CPU-heavy; when the model is loaded it can be hundreds of ms)  
   While one request was doing this, other requests had to wait.

4. **spaCy**  
   If `en_core_web_sm` or `en_core_web_trf` is loaded, `nlp(text)` is CPU-bound and can add significant latency (especially the transformer model).

---

## Fixes applied

1. **In-memory cache for dialogue config** (`app/core/dialogue_config.py`)  
   - All `get_*` config values are cached in memory for **60 seconds** (TTL).  
   - First request after startup (or after cache expiry) hits MongoDB; later requests use the cache.  
   - `refresh_config()` clears the cache so config changes can be picked up.

2. **Caching of compiled rules**  
   - **Intent:** Compiled regex list is cached for 60s so we don’t recompile on every `classify()`.  
   - **Entities:** Compiled regex patterns are cached for 60s so we don’t recompile on every `process()`.

3. **Thread pool for blocking work** (`app/orchestrator/orchestrator.py`)  
   - `intent_clf.classify(message, context)` is run in `asyncio.to_thread()`.  
   - `entity_extractor.process(message)` is run in `asyncio.to_thread()`.  
   So CPU-heavy and blocking sync code no longer blocks the event loop; other requests can be handled while they run.

---

## What can still be slow

- **First request** after startup (or after cache TTL): still hits MongoDB and compiles rules.  
- **spaCy NER** when a model is loaded: `nlp(text)` remains CPU-bound; running it in a thread pool avoids blocking the loop but doesn’t shorten that single request’s time.  
- **Redis/state** if used: sync Redis calls in the state manager still run on the main thread; for high concurrency, consider async Redis (e.g. `redis.asyncio`) or moving state access to a thread pool.

---

## Optional: make config cache TTL configurable

You can add a setting (e.g. `DIALOGUE_CONFIG_CACHE_TTL_SECONDS`) and use it in `dialogue_config.py` instead of the hardcoded `60`.
