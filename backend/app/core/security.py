import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings
from app.core.exceptions import AppError

password_hasher = PasswordHasher()
_dummy_password_hash = password_hasher.hash(secrets.token_urlsafe(32))


@dataclass(frozen=True)
class AuthContext:
    user_id: UUID
    family_id: UUID


def hash_token(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def verify_password(value: str, encoded: str | None) -> bool:
    try:
        valid = password_hasher.verify(encoded or _dummy_password_hash, value)
        return bool(valid and encoded)
    except (VerificationError, InvalidHashError):
        return False


class TokenSecurity:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _key(self) -> str:
        key = self.settings.jwt_secret_key.get_secret_value()
        if len(key) < 32:
            raise AppError("AUTH_NOT_CONFIGURED", "Configure a strong JWT_SECRET_KEY", 503)
        return key

    def access_token(self, user: UUID, family: UUID) -> str:
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "sub": str(user),
                "sid": str(family),
                "jti": str(uuid4()),
                "iat": now,
                "nbf": now,
                "exp": now + timedelta(minutes=self.settings.jwt_access_token_expire_minutes),
                "iss": "knowbase-ai",
                "aud": "knowbase-web",
                "type": "access",
            },
            self._key(),
            algorithm="HS256",
        )

    def decode_access(self, token: str) -> AuthContext:
        try:
            claims = jwt.decode(
                token,
                self._key(),
                algorithms=["HS256"],
                issuer="knowbase-ai",
                audience="knowbase-web",
                options={"require": ["exp", "iat", "nbf", "sub", "sid", "jti", "type"]},
            )
            if claims["type"] != "access":
                raise ValueError("Wrong token type")
            return AuthContext(UUID(claims["sub"]), UUID(claims["sid"]))
        except (jwt.InvalidTokenError, ValueError, TypeError) as exc:
            raise AppError("UNAUTHENTICATED", "Authentication is required", 401) from exc

    def csrf_token(self, refresh: str | None) -> str:
        payload = f"{int(time.time())}.{secrets.token_urlsafe(24)}.{hash_token(refresh or '')}"
        signature = hmac.new(self._key().encode(), payload.encode(), hashlib.sha256).hexdigest()
        return f"{payload}.{signature}"

    def verify_csrf(self, cookie: str | None, header: str | None, refresh: str | None) -> None:
        try:
            if not cookie or not header or not hmac.compare_digest(cookie, header):
                raise ValueError("Missing CSRF proof")
            timestamp, nonce, binding, signature = header.split(".")
            payload = f"{timestamp}.{nonce}.{binding}"
            expected = hmac.new(self._key().encode(), payload.encode(), hashlib.sha256).hexdigest()
            age = time.time() - int(timestamp)
            if not hmac.compare_digest(expected, signature) or not 0 <= age <= 3600:
                raise ValueError("Invalid or expired CSRF proof")
            if not hmac.compare_digest(binding, hash_token(refresh or "")):
                raise ValueError("CSRF proof belongs to another session")
        except (ValueError, TypeError) as exc:
            raise AppError("CSRF_FAILED", "Refresh your CSRF token and try again", 403) from exc
