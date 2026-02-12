"""Intent Engine: FastAPI app composed from modular API routers."""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.logging import configure_logging, get_logger
from app.core.exception_handlers import register_exception_handlers
from app.gateway.logging_middleware import LoggingMiddleware
from app.api import health_router, v1_router

# Centralized logging (env: LOG_LEVEL, JSON_LOGS)
configure_logging(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    json_logs=os.environ.get("JSON_LOGS", "true").lower() in ("1", "true", "yes"),
)
logger = get_logger(__name__)

app = FastAPI(
    title="Intent Engine API",
    description="API + Conversation, State, NLP, Dialogue Orchestration",
    version="1.0.0",
)

# Exception handlers first so they wrap all routes
register_exception_handlers(app)

# Middleware
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.add_middleware(LoggingMiddleware)

# Modular routers
app.include_router(health_router)
app.include_router(v1_router)
