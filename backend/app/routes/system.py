from fastapi import APIRouter

from app.controllers.system import health, readiness
from app.schemas.system import HealthResponse, ReadinessResponse

router = APIRouter(tags=["system"])
router.add_api_route("/health", health, methods=["GET"], response_model=HealthResponse)
router.add_api_route(
    "/ready",
    readiness,
    methods=["GET"],
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse}},
)
