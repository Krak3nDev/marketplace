from datetime import UTC, datetime

from starlette.requests import Request
from starlette.responses import Response

from marketplace.infrastructure.session_id_provider import SESSION_COOKIE

__all__ = ["clear_session_cookie", "read_session_cookie", "set_session_cookie"]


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
