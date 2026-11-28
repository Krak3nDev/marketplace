from dataclasses import dataclass
from datetime import UTC, datetime

from marketplace.application.common.transaction_manager import TransactionManager
from marketplace.domain.entities.session import Session
from marketplace.domain.entities.session_repository import SessionRepository
from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.repository import UserRepository
from marketplace.domain.entities.user.value_objects import Password
from marketplace.domain.value_objects import Email

__all__ = ["InvalidCredentials", "LogInCommand", "LogInRequest", "LoggedIn"]


@dataclass(frozen=True, kw_only=True)
class LogInRequest:
    email: Email
    password: Password
    user_agent: str | None
    ip_address: str | None


@dataclass(frozen=True, kw_only=True)
class LoggedIn:
    session_id: str
    expires_at: datetime


@dataclass(frozen=True, kw_only=True)
class InvalidCredentials:
    """Unknown email and wrong password look the same to the caller (no account enumeration)."""


class LogInCommand:
    def __init__(
        self,
        *,
        users: UserRepository,
        sessions: SessionRepository,
        hasher: PasswordHasher,
        transaction_manager: TransactionManager,
    ) -> None:
        self._users = users
        self._sessions = sessions
        self._hasher = hasher
        self._transaction_manager = transaction_manager

    async def execute(self, *, request: LogInRequest) -> LoggedIn | InvalidCredentials:
        user = await self._users.by_email(request.email)
        if user is None:
            self._hasher.verify(request.password, self._hasher.dummy_hash())  # same work as a real check
            return InvalidCredentials()
        if not self._hasher.verify(request.password, user.hashed_password):
            return InvalidCredentials()
        session = Session.open(
            user_id=user.id, now=datetime.now(UTC), user_agent=request.user_agent, ip_address=request.ip_address
        )
        self._sessions.add(session)
        await self._transaction_manager.commit()
        return LoggedIn(session_id=session.session_id, expires_at=session.expires_at)
