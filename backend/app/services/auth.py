from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import AppError
from app.core.security import AuthContext, TokenSecurity
from app.integrations.rate_limit import AuthRateLimiter
from app.models.user import User
from app.services.refresh_tokens import RefreshTokenService
from app.services.users import UserService


@dataclass(frozen=True)
class AuthResult:
    user: User
    access: str
    refresh: str


class AuthService:
    """Owns multi-model transactions; each participating service owns its repository."""

    def __init__(
        self,
        factory: sessionmaker[Session],
        users: UserService,
        tokens: RefreshTokenService,
        security: TokenSecurity,
        limiter: AuthRateLimiter,
    ):
        self.factory = factory
        self.users = users
        self.tokens = tokens
        self.security = security
        self.limiter = limiter

    def _result(self, session: Session, user: User) -> AuthResult:
        raw, family = self.tokens.issue(session, user.id)
        return AuthResult(user, self.security.access_token(user.id, family), raw)

    def register(self, full_name: str, email: str, password: str, remote: str) -> AuthResult:
        self.limiter.check(remote, email.upper())
        try:
            with self.factory.begin() as session:
                user = self.users.register(session, full_name, email, password)
                result = self._result(session, user)
            return result
        except IntegrityError as exc:
            raise AppError("EMAIL_UNAVAILABLE", "Registration could not be completed", 409) from exc

    def login(self, email: str, password: str, remote: str) -> AuthResult:
        self.limiter.check(remote, email.upper())
        with self.factory.begin() as session:
            user = self.users.authenticate(session, email, password)
            result = self._result(session, user)
        return result

    def refresh(self, raw: str, remote: str) -> AuthResult:
        self.limiter.check(remote)
        with self.factory.begin() as session:
            rotated = self.tokens.rotate(session, raw)
            if rotated is not None:
                user_id, replacement, family = rotated
                user = self.users.get_active(session, user_id)
                result = AuthResult(user, self.security.access_token(user.id, family), replacement)
        # Reuse revocation must commit before raising; raising inside the scope would undo it.
        if rotated is None:
            raise AppError("SESSION_REUSED", "Session was revoked. Sign in again", 401)
        return result

    def authenticate(self, access: str) -> AuthContext:
        context = self.security.decode_access(access)
        with self.factory() as session:
            self.users.get_active(session, context.user_id)
            self.tokens.assert_active(session, context.user_id, context.family_id)
        return context

    def profile(self, context: AuthContext) -> User:
        with self.factory() as session:
            return self.users.get_active(session, context.user_id)

    def logout(self, raw: str | None) -> None:
        if raw:
            with self.factory.begin() as session:
                self.tokens.revoke_token_family(session, raw)

    def change_password(self, context: AuthContext, current: str, new: str):
        with self.factory.begin() as session:
            self.users.change_password(session, context.user_id, current, new)
            self.tokens.revoke_user(session, context.user_id)
