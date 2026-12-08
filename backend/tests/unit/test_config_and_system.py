from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, SecretStr, ValidationError

from app.core.config import Settings, get_settings
from app.dependencies.system import get_system_service
from app.main import create_app
from app.services.system import SystemService


def test_startup_without_provider_credentials():
    settings = Settings(_env_file=None, openai_api_key="", llm_model="")
    assert settings.openai_api_key.get_secret_value() == ""
    assert settings.app_name == "Knowbase AI"


@pytest.mark.parametrize("size,overlap", [(100, 100), (100, 101), (100, -1)])
def test_invalid_chunk_configuration(size, overlap):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, rag_chunk_size=size, rag_chunk_overlap=overlap)


def test_production_requires_secure_configuration():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", jwt_secret_key="")
    settings = Settings(
        _env_file=None,
        app_env="production",
        jwt_secret_key=SecretStr("x" * 48),
        frontend_url="https://knowbase.example",
        backend_url="https://api.knowbase.example",
        minio_secure=True,
    )
    assert settings.app_env == "production"


class HealthDouble:
    def __init__(self, healthy: bool):
        self.healthy = healthy

    async def check(self):
        return {"postgres": True, "redis": True, "qdrant": self.healthy, "minio": True}


@pytest.fixture
def application():
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)
    yield app
    app.dependency_overrides.clear()


def test_liveness_is_independent_of_infrastructure(application):
    with TestClient(application) as client:
        response = client.get("/health", headers={"x-request-id": "untrusted-client-value"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "application": "Knowbase AI"}
    UUID(response.headers["x-request-id"])
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("healthy,status", [(True, 200), (False, 503)])
def test_readiness_reports_actual_dependency_results(application, healthy, status):
    application.dependency_overrides[get_system_service] = lambda: SystemService(
        HealthDouble(healthy)
    )
    with TestClient(application) as client:
        response = client.get("/ready")
    assert response.status_code == status
    assert response.json()["checks"]["qdrant"] is healthy


def test_not_found_has_consistent_error_and_request_id(application):
    with TestClient(application) as client:
        response = client.get("/does-not-exist?password=private-value")
    assert response.status_code == 404
    assert response.json()["success"] is False
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    assert "private-value" not in response.text


def test_validation_does_not_echo_private_inputs(application):
    class Body(BaseModel):
        quantity: int

    def controller(body: Body):
        return {"quantity": body.quantity}

    application.add_api_route("/test-validation", controller, methods=["POST"])
    with TestClient(application) as client:
        response = client.post("/test-validation", json={"quantity": "secret-input"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "secret-input" not in response.text


def test_unexpected_errors_keep_request_ids_without_private_details(application):
    def controller():
        raise RuntimeError("private-provider-detail")

    application.add_api_route("/test-failure", controller, methods=["GET"])
    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/test-failure")
    assert response.status_code == 500
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    assert "private-provider-detail" not in response.text
