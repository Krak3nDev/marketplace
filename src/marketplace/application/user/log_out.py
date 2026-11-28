from dataclasses import dataclass
from datetime import UTC, datetime
from typing import assert_never

from marketplace.application.common.transaction_manager import TransactionManager
from marketplace.domain.entities.session import ActiveSession, ExpiredSession, RevokedSession
from marketplace.domain.entities.session_repository import SessionRepository

__all__ = ["LogOutCommand", "LogOutRequest", "LoggedOut", "NoSession"]


@dataclass(frozen=True, kw_only=True)
class LogOutRequest:
    session_id: str | None


@dataclass(frozen=True, kw_only=True)
class LoggedOut:
    pass


@dataclass(frozen=True, kw_only=True)
class NoSession:
    """No cookie, an unknown id, or a session that is already revoked or expired."""


class LogOutCommand:
    def __init__(self, *, sessions: SessionRepository, transaction_manager: TransactionManager) -> None:
        self._sessions = sessions
        self._transaction_manager = transaction_manager

    async def execute(self, *, request: LogOutRequest) -> LoggedOut | NoSession:
        session = await self._sessions.by_id(request.session_id) if request.session_id else None
        if session is None:
            return NoSession()
        now = datetime.now(UTC)
        match session.state(now=now):
            case ActiveSession():
                session.revoke(now=now)
                await self._transaction_manager.commit()
                return LoggedOut()
            case RevokedSession() | ExpiredSession():
                return NoSession()
            case state:
                assert_never(state)
