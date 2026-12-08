from typing import Annotated

from fastapi import Depends, Request, Response

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import AuthContext, TokenSecurity
from app.dependencies.auth import cookie_names, get_auth_service, read_cookies, require_actor
from app.enums.system import AppEnvironment
from app.schemas.auth import (
    AuthCookies,
    ChangePasswordInput,
    CsrfOutput,
    LoginInput,
    RegisterInput,
    UserOutput,
)
from app.schemas.common import ApiResponse
from app.services.auth import AuthResult, AuthService


def _set_cookie(response: Response, kind: str, value: str, seconds: int):
    response.set_cookie(
        cookie_names()[kind],
        value,
        max_age=seconds,
        secure=get_settings().app_env == AppEnvironment.PRODUCTION,
        httponly=True,
        samesite="strict",
        path="/",
    )


def _clear_cookies(response: Response):
    for name in cookie_names().values():
        response.delete_cookie(
            name,
            path="/",
            httponly=True,
            samesite="strict",
            secure=get_settings().app_env == AppEnvironment.PRODUCTION,
        )


def _auth_response(response: Response, result: AuthResult) -> ApiResponse[UserOutput]:
    settings = get_settings()
    _set_cookie(response, "access", result.access, settings.jwt_access_token_expire_minutes * 60)
    _set_cookie(response, "refresh", result.refresh, settings.jwt_refresh_token_expire_days * 86400)
    # JS obtains the proof from GET /auth/csrf; authentication tokens remain HTTP-only.
    _set_cookie(response, "csrf", TokenSecurity(settings).csrf_token(result.refresh), 3600)
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(data=UserOutput.model_validate(result.user))


def csrf(response: Response, cookies: Annotated[AuthCookies, Depends(read_cookies)]):
    token = TokenSecurity(get_settings()).csrf_token(cookies.refresh)
    _set_cookie(response, "csrf", token, 3600)
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(data=CsrfOutput(csrf_token=token))


def register(
    data: RegisterInput,
    request: Request,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    remote = request.client.host if request.client else "unknown"
    result = service.register(
        data.full_name, str(data.email), data.password.get_secret_value(), remote
    )
    return _auth_response(response, result)


def login(
    data: LoginInput,
    request: Request,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    remote = request.client.host if request.client else "unknown"
    return _auth_response(
        response, service.login(str(data.email), data.password.get_secret_value(), remote)
    )


def refresh(
    request: Request,
    response: Response,
    cookies: Annotated[AuthCookies, Depends(read_cookies)],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    if not cookies.refresh:
        raise AppError("UNAUTHENTICATED", "Session has expired", 401)
    remote = request.client.host if request.client else "unknown"
    return _auth_response(response, service.refresh(cookies.refresh, remote))


def logout(
    response: Response,
    cookies: Annotated[AuthCookies, Depends(read_cookies)],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    service.logout(cookies.refresh)
    _clear_cookies(response)
    return ApiResponse[None](data=None, message="Signed out")


def me(
    response: Response,
    actor: Annotated[AuthContext, Depends(require_actor)],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(data=UserOutput.model_validate(service.profile(actor)))


def change_password(
    data: ChangePasswordInput,
    response: Response,
    actor: Annotated[AuthContext, Depends(require_actor)],
    service: Annotated[AuthService, Depends(get_auth_service)],
):
    service.change_password(
        actor, data.current_password.get_secret_value(), data.new_password.get_secret_value()
    )
    _clear_cookies(response)
    return ApiResponse[None](data=None, message="Password changed. Sign in again")
