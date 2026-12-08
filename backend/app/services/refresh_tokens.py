import secrets
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import hash_token
from app.models.common import utc_now
from app.models.refresh_token import RefreshToken
from app.repositories.refresh_tokens import RefreshTokenRepository


class RefreshTokenService:
    def __init__(self, repository: RefreshTokenRepository, settings: Settings):
        self.repository = repository
        self.settings = settings

    def issue(self, session: Session, user_id: UUID, family_id: UUID | None = None):
        family = family_id or uuid4()
        raw = secrets.token_urlsafe(48)
        record = RefreshToken(
            user_id=user_id,
            token_hash=hash_token(raw),
            token_family_id=family,
            expires_at=utc_now() + timedelta(days=self.settings.jwt_refresh_token_expire_days),
        )
        self.repository.create(session, record)
        return raw, family

    def rotate(self, session: Session, raw: str):
        record = self.repository.get_locked(session, hash_token(raw))
        now = utc_now()
        if record is None or record.expires_at <= now:
            raise AppError("UNAUTHENTICATED", "Session has expired", 401)
        if record.revoked_at is not None:
            self.repository.revoke_family(session, record.token_family_id, now)
            return None
        self.repository.mark_revoked(session, record, now)
        replacement, family = self.issue(session, record.user_id, record.token_family_id)
        return record.user_id, replacement, family

    def assert_active(self, session: Session, user: UUID, family: UUID):
        if not self.repository.active_family(session, family, user, utc_now()):
            raise AppError("UNAUTHENTICATED", "Session has expired or been revoked", 401)

    def revoke_token_family(self, session: Session, raw: str):
        record = self.repository.get_locked(session, hash_token(raw))
        if record is not None:
            self.repository.revoke_family(session, record.token_family_id, utc_now())

    def revoke_user(self, session: Session, user_id: UUID):
        self.repository.revoke_user(session, user_id, utc_now())
