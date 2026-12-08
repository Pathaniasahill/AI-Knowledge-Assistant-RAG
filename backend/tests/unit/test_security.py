from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import TokenSecurity, password_hasher, verify_password


@pytest.fixture
def security():
    return TokenSecurity(Settings(_env_file=None, jwt_secret_key="test-signing-key-" * 4))


def test_password_is_hashed_and_verified():
    encoded = password_hasher.hash("A long test password!")
    assert encoded.startswith("$argon2id$")
    assert verify_password("A long test password!", encoded)
    assert not verify_password("wrong", encoded)
    assert not verify_password("wrong", None)


def test_jwt_subject_and_session_are_signed_and_validated(security):
    user, family = uuid4(), uuid4()
    token = security.access_token(user, family)
    actor = security.decode_access(token)
    assert actor.user_id == user and actor.family_id == family
    with pytest.raises(AppError):
        security.decode_access(token + "tampered")


def test_expired_tokens_are_rejected(security):
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(uuid4()),
            "sid": str(uuid4()),
            "jti": str(uuid4()),
            "iat": now - timedelta(hours=2),
            "nbf": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
            "iss": "knowbase-ai",
            "aud": "knowbase-web",
            "type": "access",
        },
        security.settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )
    with pytest.raises(AppError):
        security.decode_access(token)


def test_csrf_signature_cookie_and_session_binding(security):
    token = security.csrf_token("session-one")
    security.verify_csrf(token, token, "session-one")
    for cookie, header, refresh in [
        (None, token, "session-one"),
        (token, token + "x", "session-one"),
        (token, token, "session-two"),
    ]:
        with pytest.raises(AppError):
            security.verify_csrf(cookie, header, refresh)
