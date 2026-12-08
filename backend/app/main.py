import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.config import get_settings
from app.core.exceptions import (
    AppError,
    app_error_handler,
    error_response,
    http_error_handler,
    validation_error_handler,
)
from app.core.logging import configure_logging
from app.middleware.request_context import RequestContextMiddleware
from app.routes.auth import router as auth_router
from app.routes.knowledge_bases import router as knowledge_base_router
from app.routes.system import router as system_router
from app.schemas.common import ErrorResponse


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        responses={
            code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 422, 429, 500, 503)
        },
    )
    application.add_exception_handler(AppError, app_error_handler)
    application.add_exception_handler(RequestValidationError, validation_error_handler)
    application.add_exception_handler(HTTPException, http_error_handler)

    @application.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logging.getLogger("knowbase.errors").error(
            "request_failed",
            extra={
                "request_id": getattr(request.state, "request_id", "unknown"),
                "error_category": type(exc).__name__,
            },
        )
        return error_response(request, 500, "INTERNAL_ERROR", "An unexpected error occurred")

    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
        expose_headers=["X-Request-ID"],
    )
    application.include_router(system_router)
    application.include_router(auth_router)
    application.include_router(knowledge_base_router)
    return application


app = create_app()
