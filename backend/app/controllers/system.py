from typing import Annotated

from fastapi import Depends, Response

from app.core.config import Settings, get_settings
from app.dependencies.system import get_system_service
from app.enums.system import ReadinessStatus
from app.schemas.system import HealthResponse, ReadinessResponse
from app.services.system import SystemService


def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    return HealthResponse(application=settings.app_name)


async def readiness(
    response: Response,
    service: Annotated[SystemService, Depends(get_system_service)],
) -> ReadinessResponse:
    checks = await service.readiness()
    ready = all(checks.values())
    response.status_code = 200 if ready else 503
    return ReadinessResponse(
        status=ReadinessStatus.READY if ready else ReadinessStatus.UNAVAILABLE, checks=checks
    )
