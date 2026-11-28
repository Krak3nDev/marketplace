from datetime import UTC, datetime
from typing import assert_never

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.session_id_source import SessionIdSource
from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import UnauthenticatedException
from marketplace.domain.entities.session import ActiveSession, ExpiredSession, RevokedSession
from marketplace.domain.entities.session_repository import SessionRepository

__all__ = ["HTTPIdentityProvider"]


class HTTPIdentityProvider(IdProvider):
    """Resolves the signed-in user from the session cookie; anything else is a 401 for the global handler."""

    def __init__(self, session_id_getter: SessionIdSource, session_repo: SessionRepository) -> None:
        self._session_repo = session_repo
        self._session_id_getter = session_id_getter
        self._user_id: int | None = None

    async def get_current_user_id(self) -> int:
        if self._user_id is not None:
            return self._user_id
        session_id = self._session_id_getter.get()
        session = await self._session_repo.by_id(session_id) if session_id else None
        if session is None:
            raise UnauthenticatedException(code=ErrorCode.APP_AUTH_REQUIRED, message="Sign in to continue")
        now = datetime.now(UTC)
        match session.state(now=now):
            case ActiveSession(user_id=user_id):
                session.extend(now=now)
                await self._session_repo.save_expiry(session)
                self._user_id = user_id
                return user_id
            case RevokedSession() | ExpiredSession():
                raise UnauthenticatedException(code=ErrorCode.APP_AUTH_REQUIRED, message="The session has ended")
            case state:
                assert_never(state)
