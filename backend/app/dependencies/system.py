from app.core.config import get_settings
from app.integrations.health import InfrastructureHealth
from app.services.system import SystemService


def get_system_service() -> SystemService:
    return SystemService(InfrastructureHealth(get_settings()))
