from fastapi import APIRouter, Depends

from app.controllers import auth
from app.dependencies.auth import require_csrf
from app.schemas.auth import CsrfOutput, UserOutput
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
protected = [Depends(require_csrf)]
router.add_api_route("/csrf", auth.csrf, methods=["GET"], response_model=ApiResponse[CsrfOutput])
router.add_api_route(
    "/register",
    auth.register,
    methods=["POST"],
    status_code=201,
    dependencies=protected,
    response_model=ApiResponse[UserOutput],
)
router.add_api_route(
    "/login",
    auth.login,
    methods=["POST"],
    dependencies=protected,
    response_model=ApiResponse[UserOutput],
)
router.add_api_route(
    "/refresh",
    auth.refresh,
    methods=["POST"],
    dependencies=protected,
    response_model=ApiResponse[UserOutput],
)
router.add_api_route(
    "/logout",
    auth.logout,
    methods=["POST"],
    dependencies=protected,
    response_model=ApiResponse[None],
)
router.add_api_route("/me", auth.me, methods=["GET"], response_model=ApiResponse[UserOutput])
router.add_api_route(
    "/change-password",
    auth.change_password,
    methods=["POST"],
    dependencies=protected,
    response_model=ApiResponse[None],
)
