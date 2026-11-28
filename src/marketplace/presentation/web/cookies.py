from datetime import UTC, datetime

from starlette.requests import Request
from starlette.responses import Response

from marketplace.application.common.session_id_source import SessionIdSource

__all__ = [
    "SESSION_COOKIE",
    "RequestSessionIdSource",
    "clear_session_cookie",
    "read_session_cookie",
    "set_session_cookie",
]

SESSION_COOKIE = "session_id"


def set_session_cookie(*, response: Response, session_id: str, expires_at: datetime) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session_id,
        httponly=True,
        secure=False,
        samesite="lax",
        expires=expires_at,
        max_age=max(int((expires_at - datetime.now(UTC)).total_seconds()), 0),
    )


def clear_session_cookie(*, response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE)


def read_session_cookie(*, request: Request) -> str | None:
    return request.cookies.get(SESSION_COOKIE)


class RequestSessionIdSource(SessionIdSource):
    """The session id of the current HTTP request (its cookie)."""

    def __init__(self, request: Request) -> None:
        self._request = request

    def get(self) -> str | None:
        return read_session_cookie(request=self._request)
