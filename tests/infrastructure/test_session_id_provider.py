"""Who is signed in: a live session gives the user (once per request), everything else is a 401 that says why."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import UnauthenticatedException
from marketplace.domain.entities.session import SESSION_TTL, Session
from marketplace.infrastructure.session_id_provider import HTTPIdentityProvider


@dataclass(frozen=True)
class Cookie:
    value: str | None

    def get(self) -> str | None:
        return self.value


@dataclass
class Sessions:
    rows: dict[str, Session] = field(default_factory=dict)
    lookups: list[str] = field(default_factory=list)
    saved: list[str] = field(default_factory=list)

    async def by_id(self, session_id: str) -> Session | None:
        self.lookups.append(session_id)
        return self.rows.get(session_id)

    def add(self, session: Session) -> None:
        self.rows[session.session_id] = session

    async def save_expiry(self, session: Session) -> None:
        self.saved.append(session.session_id)


def _session(*, opened: datetime, revoked: bool = False) -> Session:
    session = Session.open(user_id=7, now=opened, user_agent=None, ip_address=None)
    if revoked:
        session.revoke(now=opened)
    return session


@pytest.mark.asyncio
async def test_a_live_session_is_extended_and_read_once_per_request() -> None:
    session = _session(opened=datetime.now(UTC) - timedelta(minutes=30))
    sessions = Sessions({session.session_id: session})
    provider = HTTPIdentityProvider(Cookie(session.session_id), sessions)
    assert await provider.get_current_user_id() == 7
    assert await provider.get_current_user_id() == 7
    assert sessions.lookups == [session.session_id]
    assert sessions.saved == [session.session_id]  # the sliding expiry is written once, even by a read
    assert session.expires_at > datetime.now(UTC) + SESSION_TTL - timedelta(minutes=1)


@pytest.mark.parametrize("cookie", [None, "", "no-such-session"])
@pytest.mark.asyncio
async def test_no_session_asks_to_sign_in(cookie: str | None) -> None:
    sessions = Sessions()
    with pytest.raises(UnauthenticatedException) as error:
        await HTTPIdentityProvider(Cookie(cookie), sessions).get_current_user_id()
    assert (error.value.code, error.value.message) == (ErrorCode.APP_AUTH_REQUIRED, "Sign in to continue")
    assert sessions.lookups == ([cookie] if cookie else [])  # an empty cookie never reaches the database
    assert sessions.saved == []


@pytest.mark.parametrize(
    "session",
    [
        _session(opened=datetime.now(UTC), revoked=True),
        _session(opened=datetime.now(UTC) - SESSION_TTL - timedelta(seconds=1)),
    ],
    ids=["revoked", "expired"],
)
@pytest.mark.asyncio
async def test_an_ended_session_says_so(session: Session) -> None:
    provider = HTTPIdentityProvider(Cookie(session.session_id), Sessions({session.session_id: session}))
    with pytest.raises(UnauthenticatedException) as error:
        await provider.get_current_user_id()
    assert (error.value.code, error.value.message) == (ErrorCode.APP_AUTH_REQUIRED, "The session has ended")
