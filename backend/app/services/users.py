from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import password_hasher, verify_password
from app.repositories.users import UserRepository


class UserService:
    def __init__(self, repository: UserRepository):
        self.repository = repository

    def get_active(self, session: Session, user_id: UUID):
        user = self.repository.get(session, user_id)
        if user is None or not user.is_active:
            raise AppError("UNAUTHENTICATED", "Authentication is required", 401)
        return user

    def register(self, session: Session, full_name: str, email: str, password: str):
        canonical_email = email.upper()
        if self.repository.by_email(session, canonical_email):
            raise AppError("EMAIL_UNAVAILABLE", "Registration could not be completed", 409)
        return self.repository.create(
            session, full_name, canonical_email, password_hasher.hash(password)
        )

    def authenticate(self, session: Session, email: str, password: str):
        user = self.repository.by_email(session, email.upper())
        valid = verify_password(password, user.password_hash if user else None)
        if not valid or user is None or not user.is_active:
            raise AppError("INVALID_CREDENTIALS", "Email or password is incorrect", 401)
        return user

    def change_password(self, session: Session, user_id: UUID, current: str, new: str):
        user = self.get_active(session, user_id)
        if not verify_password(current, user.password_hash):
            raise AppError("INVALID_CREDENTIALS", "Current password is incorrect", 401)
        self.repository.change_password(session, user, password_hasher.hash(new))
