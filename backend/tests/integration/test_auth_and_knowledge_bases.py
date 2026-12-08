import os
import re
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import TokenSecurity
from app.dependencies.auth import get_auth_service
from app.dependencies.knowledge_bases import get_knowledge_base_service
from app.enums.users import UserRole
from app.main import create_app
from app.repositories.knowledge_bases import KnowledgeBaseRepository
from app.repositories.refresh_tokens import RefreshTokenRepository
from app.repositories.users import UserRepository
from app.services.auth import AuthService
from app.services.knowledge_bases import KnowledgeBaseService
from app.services.refresh_tokens import RefreshTokenService
from app.services.users import UserService


class TestOnlyLimiter:
    __test__ = False

    def check(self, remote, identity=""):
        pass


@pytest.fixture
def database():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to opt into an isolated PostgreSQL test schema")
    schema = f"knowbase_test_{uuid4().hex}"
    assert re.fullmatch(r"knowbase_test_[0-9a-f]{32}", schema)
    admin = create_engine(url, connect_args={"connect_timeout": 3})
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        url, connect_args={"options": f"-csearch_path={schema}", "connect_timeout": 3}
    )
    try:
        # Exercise actual Alembic migrations rather than replacing them with create_all.
        with engine.connect() as connection:
            config = Config("alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            command.check(config)
        yield sessionmaker(engine, expire_on_commit=False)
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture
def services(database):
    settings = Settings(_env_file=None, app_env="test", jwt_secret_key="test-signing-key-" * 4)
    users = UserService(UserRepository())
    tokens = RefreshTokenService(RefreshTokenRepository(), settings)
    security = TokenSecurity(settings)
    auth = AuthService(database, users, tokens, security, TestOnlyLimiter())
    bases = KnowledgeBaseService(database, KnowledgeBaseRepository())
    return settings, auth, bases


@pytest.fixture
def client(services, monkeypatch):
    settings, auth, bases = services
    monkeypatch.setattr("app.dependencies.auth.get_settings", lambda: settings)
    monkeypatch.setattr("app.controllers.auth.get_settings", lambda: settings)
    application = create_app()
    application.dependency_overrides[get_auth_service] = lambda: auth
    application.dependency_overrides[get_knowledge_base_service] = lambda: bases
    with TestClient(application) as http:
        yield http
    application.dependency_overrides.clear()


def headers(client):
    response = client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    return {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": response.json()["data"]["csrf_token"],
    }


def register(client, email="person@example.com"):
    return client.post(
        "/api/v1/auth/register",
        headers=headers(client),
        json={
            "full_name": "Test Person",
            "email": email,
            "password": "A long test password!",
        },
    )


def test_registration_cookies_profile_and_logout(client):
    response = register(client)
    assert response.status_code == 201
    assert response.json()["data"]["role"] == UserRole.USER
    assert "password" not in response.text and "token" not in response.text
    assert all("HttpOnly" in cookie for cookie in response.headers.get_list("set-cookie"))
    assert client.get("/api/v1/auth/me").status_code == 200
    assert client.post("/api/v1/auth/logout", headers=headers(client)).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_input_validation_forbids_self_elevation_and_unknown_ownership(client):
    response = client.post(
        "/api/v1/auth/register",
        headers=headers(client),
        json={
            "full_name": "Test",
            "email": "test@example.com",
            "password": "A long test password!",
            "role": "ADMIN",
        },
    )
    assert response.status_code == 422
    assert register(client).status_code == 201
    response = client.post(
        "/api/v1/knowledge-bases",
        headers=headers(client),
        json={
            "name": "Private",
            "user_id": str(uuid4()),
        },
    )
    assert response.status_code == 422


def test_csrf_and_origin_are_required_for_mutation(client):
    assert register(client).status_code == 201
    assert client.post("/api/v1/knowledge-bases", json={"name": "Private"}).status_code == 403
    proof = headers(client)
    proof["Origin"] = "https://attacker.example"
    assert (
        client.post("/api/v1/knowledge-bases", headers=proof, json={"name": "Private"}).status_code
        == 403
    )


def test_csrf_is_bound_to_the_rotated_refresh_cookie(client):
    assert register(client).status_code == 201
    old_proof = headers(client)
    assert client.post("/api/v1/auth/refresh", headers=old_proof).status_code == 200
    assert (
        client.post(
            "/api/v1/knowledge-bases", headers=old_proof, json={"name": "Private"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/knowledge-bases", headers=headers(client), json={"name": "Private"}
        ).status_code
        == 201
    )


def test_knowledge_base_crud_and_pagination(client):
    assert register(client).status_code == 201
    response = client.post(
        "/api/v1/knowledge-bases",
        headers=headers(client),
        json={"name": "Research", "description": "Original"},
    )
    assert response.status_code == 201
    resource = response.json()["data"]["id"]
    path = f"/api/v1/knowledge-bases/{resource}"
    assert client.get(path).json()["data"]["name"] == "Research"
    response = client.patch(path, headers=headers(client), json={"description": "Updated"})
    assert response.json()["data"]["description"] == "Updated"
    listing = client.get("/api/v1/knowledge-bases?search=research&limit=1").json()["data"]
    assert listing["total"] == 1 and len(listing["items"]) == 1
    assert client.get("/api/v1/knowledge-bases?limit=1.5").status_code == 422
    assert client.get("/api/v1/knowledge-bases?limit=101").status_code == 422
    assert client.patch(path, headers=headers(client), json={"name": "  "}).status_code == 422
    assert (
        client.patch(path, headers=headers(client), json={"description": None}).status_code == 422
    )
    assert client.delete(path, headers=headers(client)).status_code == 200
    assert client.get(path).status_code == 404


def test_cross_user_reads_counts_updates_and_deletes_are_denied(client):
    assert register(client, "alice@example.com").status_code == 201
    response = client.post(
        "/api/v1/knowledge-bases", headers=headers(client), json={"name": "Alice's private notes"}
    )
    resource = response.json()["data"]["id"]
    client.cookies.clear()
    assert register(client, "bob@example.com").status_code == 201
    assert client.get("/api/v1/knowledge-bases").json()["data"]["total"] == 0
    path = f"/api/v1/knowledge-bases/{resource}"
    assert client.get(path).status_code == 404
    assert client.patch(path, headers=headers(client), json={"name": "Stolen"}).status_code == 404
    assert client.delete(path, headers=headers(client)).status_code == 404


def test_wrong_password_and_duplicate_case_variant_email(client):
    assert register(client).status_code == 201
    assert register(client, "PERSON@example.com").status_code == 409
    response = client.post(
        "/api/v1/auth/login",
        headers=headers(client),
        json={"email": "person@example.com", "password": "Wrong"},
    )
    assert response.status_code == 401


def test_password_change_revokes_all_sessions(client, services):
    _, auth, _ = services
    assert register(client).status_code == 201
    other = auth.login("person@example.com", "A long test password!", "test")
    response = client.post(
        "/api/v1/auth/change-password",
        headers=headers(client),
        json={
            "current_password": "A long test password!",
            "new_password": "Another strong test password!",
        },
    )
    assert response.status_code == 200
    with pytest.raises(AppError):
        auth.authenticate(other.access)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_refresh_rotation_reuse_revocation_commits(services):
    _, auth, _ = services
    result = auth.register("Person", "person@example.com", "A long test password!", "test")
    replacement = auth.refresh(result.refresh, "test")
    assert replacement.refresh != result.refresh
    assert auth.authenticate(replacement.access)
    with pytest.raises(AppError) as error:
        auth.refresh(result.refresh, "test")
    assert error.value.code == "SESSION_REUSED"
    with pytest.raises(AppError):
        auth.authenticate(replacement.access)
    with pytest.raises(AppError):
        auth.refresh(replacement.refresh, "test")


def test_dependent_registration_writes_roll_back_together(services, database, monkeypatch):
    _, auth, _ = services

    def fail(*args, **kwargs):
        raise RuntimeError("Simulated token write failure")

    monkeypatch.setattr(auth.tokens.repository, "create", fail)
    with pytest.raises(RuntimeError):
        auth.register("Person", "rollback@example.com", "A long test password!", "test")
    with database() as session:
        assert auth.users.repository.by_email(session, "ROLLBACK@EXAMPLE.COM") is None


def test_linked_writes_receive_the_same_session(services, monkeypatch):
    _, auth, _ = services
    sessions = []
    for repo in (auth.users.repository, auth.tokens.repository):
        original = repo.create

        def spy(session, *args, _original=original, **kwargs):
            sessions.append(session)
            return _original(session, *args, **kwargs)

        monkeypatch.setattr(repo, "create", spy)
    auth.register("Person", "propagation@example.com", "A long test password!", "test")
    assert len(sessions) == 2 and sessions[0] is sessions[1]
