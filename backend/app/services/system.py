from app.integrations.health import InfrastructureHealth


class SystemService:
    def __init__(self, infrastructure: InfrastructureHealth) -> None:
        self.infrastructure = infrastructure

    async def readiness(self) -> dict[str, bool]:
        return await self.infrastructure.check()
