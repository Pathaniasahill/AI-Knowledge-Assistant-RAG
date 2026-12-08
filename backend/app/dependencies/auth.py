from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header, Request
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.exceptions import AppError
from app.core.security import AuthContext, TokenSecurity
from app.enums.system import AppEnvironment
from app.integrations.rate_limit import AuthRateLimiter
from app.repositories.refresh_tokens import RefreshTokenRepository
from app.repositories.users import UserRepository
from app.schemas.auth import AuthCookies
from app.services.auth import AuthService
from app.services.refresh_tokens import RefreshTokenService
from app.services.users import UserService


def cookie_names() -> dict[str, str]:
    prefix = "__Host-" if get_settings().app_env == AppEnvironment.PRODUCTION else ""
    return {kind: f"{prefix}knowbase_{kind}" for kind in ("access", "refresh", "csrf")}


def read_cookies(request: Request) -> AuthCookies:
    try:
        return AuthCookies.model_validate(
            {kind: request.cookies.get(name) for kind, name in cookie_names().items()}
        )
    except ValidationError as exc:
        raise AppError("INVALID_COOKIES", "Invalid authentication cookies", 400) from exc


@lru_cache
def get_auth_service() -> AuthService:
    settings = get_settings()
    return AuthService(
        get_session_factory(),
        UserService(UserRepository()),
        RefreshTokenService(RefreshTokenRepository(), settings),
        TokenSecurity(settings),
        AuthRateLimiter(settings.redis_url),
    )


def require_actor(
    cookies: Annotated[AuthCookies, Depends(read_cookies)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthContext:
    if not cookies.access:
        raise AppError("UNAUTHENTICATED", "Authentication is required", 401)
    return service.authenticate(cookies.access)


def require_csrf(
    cookies: Annotated[AuthCookies, Depends(read_cookies)],
    origin: Annotated[str | None, Header(max_length=512)] = None,
    x_csrf_token: Annotated[str | None, Header(max_length=300)] = None,
) -> None:
    settings = get_settings()
    if origin not in {settings.frontend_url, settings.backend_url}:
        raise AppError("ORIGIN_REJECTED", "Request origin is not permitted", 403)
    TokenSecurity(settings).verify_csrf(cookies.csrf, x_csrf_token, cookies.refresh)
