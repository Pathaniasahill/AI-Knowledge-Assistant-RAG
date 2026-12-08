from pydantic import BaseModel

from app.enums.system import HealthStatus, ReadinessStatus


class HealthResponse(BaseModel):
    status: HealthStatus = HealthStatus.OK
    application: str


class ReadinessResponse(BaseModel):
    status: ReadinessStatus
    checks: dict[str, bool]
