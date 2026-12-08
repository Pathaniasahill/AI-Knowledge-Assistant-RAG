from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class AppError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def error_response(request: Request, status: int, code: str, message: str) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    return JSONResponse(
        status_code=status,
        headers={"X-Request-ID": request_id, "X-Content-Type-Options": "nosniff"},
        content={
            "success": False,
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
            },
        },
    )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return error_response(request, exc.status_code, exc.code, exc.message)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Pydantic error input may contain credentials or private text. Never echo it.
    return error_response(request, 422, "VALIDATION_ERROR", "Request validation failed")


async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    response = error_response(request, exc.status_code, "HTTP_ERROR", str(exc.detail))
    if exc.headers:
        response.headers.update(exc.headers)
    return response
