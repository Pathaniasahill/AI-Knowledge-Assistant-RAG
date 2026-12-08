from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def get(self, session: Session, user_id: UUID) -> User | None:
        return session.get(User, user_id)

    def by_email(self, session: Session, email: str) -> User | None:
        return session.scalar(select(User).where(User.email == email))

    def create(self, session: Session, full_name: str, email: str, password_hash: str) -> User:
        user = User(full_name=full_name, email=email, password_hash=password_hash)
        session.add(user)
        session.flush()
        return user

    def change_password(self, session: Session, user: User, password_hash: str) -> None:
        user.password_hash = password_hash
        session.flush()
