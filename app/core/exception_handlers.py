"""Global exception handlers for FastAPI."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import IntentEngineError, StateError, NLPServiceError, ConversationError
from app.core.logging import get_logger


def register_exception_handlers(app: FastAPI) -> None:
    """Register custom and generic exception handlers on the FastAPI app."""

    @app.exception_handler(StateError)
    async def state_error_handler(request: Request, exc: StateError) -> JSONResponse:
        log = get_logger().bind(
            request_id=getattr(request.state, "request_id", None),
        )
        log.error("state_error", message=exc.message, details=exc.details)
        return JSONResponse(
            status_code=503,
            content={
                "error": "StateError",
                "message": "Temporary storage error. Please retry.",
                "details": exc.details,
            },
        )

    @app.exception_handler(NLPServiceError)
    async def nlp_error_handler(request: Request, exc: NLPServiceError) -> JSONResponse:
        log = get_logger().bind(
            request_id=getattr(request.state, "request_id", None),
        )
        log.error("nlp_error", message=exc.message, details=exc.details)
        return JSONResponse(
            status_code=503,
            content={
                "error": "NLPServiceError",
                "message": "Language processing temporarily unavailable.",
                "details": exc.details,
            },
        )

    @app.exception_handler(ConversationError)
    async def conversation_error_handler(request: Request, exc: ConversationError) -> JSONResponse:
        log = get_logger().bind(
            request_id=getattr(request.state, "request_id", None),
        )
        log.error("conversation_error", message=exc.message, details=exc.details)
        return JSONResponse(
            status_code=422,
            content={
                "error": "ConversationError",
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.exception_handler(IntentEngineError)
    async def intent_engine_error_handler(request: Request, exc: IntentEngineError) -> JSONResponse:
        log = get_logger().bind(
            request_id=getattr(request.state, "request_id", None),
        )
        log.error("intent_engine_error", message=exc.message, details=exc.details)
        return JSONResponse(
            status_code=500,
            content={
                "error": type(exc).__name__,
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        log = get_logger().bind(
            request_id=getattr(request.state, "request_id", None),
        )
        log.exception("unhandled_exception", message=str(exc))
        return JSONResponse(
            status_code=500,
            content={
                "error": "InternalServerError",
                "message": "An unexpected error occurred.",
                "details": {},
            },
        )
