from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.refresh_token import RefreshToken


class RefreshTokenRepository:
    def get_locked(self, session: Session, token_hash: str) -> RefreshToken | None:
        return session.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
        )

    def active_family(self, session: Session, family: UUID, user: UUID, now: datetime) -> bool:
        return (
            session.scalar(
                select(RefreshToken.id)
                .where(
                    RefreshToken.token_family_id == family,
                    RefreshToken.user_id == user,
                    RefreshToken.revoked_at.is_(None),
                    RefreshToken.expires_at > now,
                )
                .limit(1)
            )
            is not None
        )

    def create(self, session: Session, record: RefreshToken) -> None:
        session.add(record)
        session.flush()

    def mark_revoked(self, session: Session, record: RefreshToken, now: datetime) -> None:
        record.revoked_at = now
        session.flush()

    def revoke_family(self, session: Session, family: UUID, now: datetime) -> None:
        session.execute(
            update(RefreshToken)
            .where(RefreshToken.token_family_id == family, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    def revoke_user(self, session: Session, user: UUID, now: datetime) -> None:
        session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
