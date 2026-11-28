from datetime import UTC, datetime, timedelta

import pytest

from marketplace.application.user.log_in import InvalidCredentials, LoggedIn, LogInCommand, LogInRequest
from marketplace.application.user.log_out import LoggedOut, LogOutCommand, LogOutRequest, NoSession
from marketplace.application.user.register import EmailTaken, Registered, RegisterUserCommand, RegisterUserRequest
from marketplace.domain.entities.session import SESSION_TTL, ActiveSession, ExpiredSession, RevokedSession, Session
from marketplace.domain.entities.user.user import User
from marketplace.domain.entities.user.value_objects import Password, PasswordHash
from marketplace.domain.value_objects import Email, PersonName, Phone


class FakeHasher:
    def __init__(self) -> None:
        self.verified: list[PasswordHash] = []

    async def hash(self, password: Password) -> PasswordHash:
        return PasswordHash(f"hashed:{password.value}")

    async def verify(self, password: Password, password_hash: PasswordHash) -> bool:
        self.verified.append(password_hash)
        return password_hash.value == f"hashed:{password.value}"


class FakeTransactionManager:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1

    async def flush(self) -> None:
        return None


class FakeUsers:
    def __init__(self) -> None:
        self.by_email_map: dict[str, User] = {}
        self._seq = 1

    async def by_id(self, user_id: int) -> User | None:
        return next((u for u in self.by_email_map.values() if u.id == user_id), None)

    async def by_email(self, email: Email) -> User | None:
        return self.by_email_map.get(email.value)

    async def is_email_unique(self, email: Email) -> bool:
        return email.value not in self.by_email_map

    def add(self, user: User) -> None:
        user.id = self._seq  # stands in for Postgres assigning the id on flush
        self._seq += 1
        self.by_email_map[user.email.value] = user


class FakeSessions:
    def __init__(self) -> None:
        self.rows: dict[str, Session] = {}
        self.lookups: list[str] = []

    async def by_id(self, session_id: str) -> Session | None:
        self.lookups.append(session_id)
        return self.rows.get(session_id)

    def add(self, session: Session) -> None:
        self.rows[session.session_id] = session

    async def save_expiry(self, session: Session) -> None:
        self.rows[session.session_id] = session


def _register_request(email: str = "user@example.com") -> RegisterUserRequest:
    return RegisterUserRequest(
        first_name=PersonName("John"),
        last_name=PersonName("Doe"),
        email=Email(email),
        password=Password("supersecret"),
        phone=Phone("+380501112233"),
    )


@pytest.mark.asyncio
async def test_register_returns_registered_and_stores_hash() -> None:
    users, tm = FakeUsers(), FakeTransactionManager()
    outcome = await RegisterUserCommand(users=users, hasher=FakeHasher(), transaction_manager=tm).execute(
        request=_register_request()
    )
    assert outcome == Registered(user_id=1)
    assert users.by_email_map["user@example.com"].hashed_password == PasswordHash("hashed:supersecret")
    assert tm.commits == 1


@pytest.mark.asyncio
async def test_register_twice_returns_email_taken_without_commit() -> None:
    users, tm = FakeUsers(), FakeTransactionManager()
    command = RegisterUserCommand(users=users, hasher=FakeHasher(), transaction_manager=tm)
    await command.execute(request=_register_request())
    outcome = await command.execute(request=_register_request("USER@EXAMPLE.COM".replace("USER", "user")))
    assert outcome == EmailTaken(email=Email("user@example.com"))
    assert tm.commits == 1


async def _log_in(users: FakeUsers, sessions: FakeSessions, hasher: FakeHasher, email: str, password: str) -> object:
    command = LogInCommand(users=users, sessions=sessions, hasher=hasher, transaction_manager=FakeTransactionManager())
    return await command.execute(
        request=LogInRequest(email=Email(email), password=Password(password), user_agent=None, ip_address=None)
    )


@pytest.mark.asyncio
async def test_log_in_opens_a_session() -> None:
    users, sessions, hasher = FakeUsers(), FakeSessions(), FakeHasher()
    await RegisterUserCommand(users=users, hasher=hasher, transaction_manager=FakeTransactionManager()).execute(
        request=_register_request()
    )
    outcome = await _log_in(users, sessions, hasher, "user@example.com", "supersecret")
    assert isinstance(outcome, LoggedIn)
    assert sessions.rows[outcome.session_id].user_id == 1


@pytest.mark.asyncio
async def test_wrong_password_and_unknown_email_are_the_same_outcome() -> None:
    users, sessions, hasher = FakeUsers(), FakeSessions(), FakeHasher()
    await RegisterUserCommand(users=users, hasher=hasher, transaction_manager=FakeTransactionManager()).execute(
        request=_register_request()
    )
    hasher.verified.clear()
    assert await _log_in(users, sessions, hasher, "user@example.com", "wrong-password") == InvalidCredentials()
    assert await _log_in(users, sessions, hasher, "nobody@example.com", "supersecret") == InvalidCredentials()
    assert hasher.verified == [PasswordHash("hashed:supersecret")]  # unknown email: no hash check
    assert sessions.rows == {}


NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


def test_session_state_is_derived_from_the_row_and_the_clock() -> None:
    session = Session.open(user_id=7, now=NOW)
    assert session.state(now=NOW) == ActiveSession(user_id=7, expires_at=NOW + SESSION_TTL)
    assert session.state(now=NOW + SESSION_TTL) == ExpiredSession(expired_at=NOW + SESSION_TTL)
    session.revoke(now=NOW + timedelta(minutes=1))
    assert session.state(now=NOW + timedelta(minutes=2)) == RevokedSession(revoked_at=NOW + timedelta(minutes=1))


def test_extending_a_session_does_not_grow_its_ttl() -> None:
    # the old provider used expires_at - created_at as the TTL, so every request made it longer
    session = Session.open(user_id=7, now=NOW)
    for minutes in (10, 20, 30):
        session.extend(now=NOW + timedelta(minutes=minutes))
    assert session.expires_at == NOW + timedelta(minutes=30) + SESSION_TTL


@pytest.mark.asyncio
async def test_log_out_revokes_only_a_live_session() -> None:
    sessions, tm = FakeSessions(), FakeTransactionManager()
    session = Session.open(user_id=1, now=datetime.now(UTC))
    sessions.add(session)
    command = LogOutCommand(sessions=sessions, transaction_manager=tm)
    assert await command.execute(request=LogOutRequest(session_id=session.session_id)) == LoggedOut()
    assert await command.execute(request=LogOutRequest(session_id=session.session_id)) == NoSession()
    assert await command.execute(request=LogOutRequest(session_id=None)) == NoSession()
    assert await command.execute(request=LogOutRequest(session_id="")) == NoSession()
    assert await command.execute(request=LogOutRequest(session_id="unknown")) == NoSession()
    assert tm.commits == 1
    # no cookie (or an empty one) never reaches the database; found by mutation testing (`if session_id or True`)
    assert sessions.lookups == [session.session_id, session.session_id, "unknown"]


def test_a_session_remembers_who_opened_it_and_from_where() -> None:
    session = Session.open(user_id=7, now=NOW, user_agent="curl/8", ip_address="10.0.0.1")
    assert (session.user_id, session.created_at, session.revoked_at) == (7, NOW, None)
    assert (session.user_agent, session.ip_address) == ("curl/8", "10.0.0.1")
    assert len(session.session_id) == 36  # a uuid4


@pytest.mark.asyncio
async def test_log_in_records_the_client_on_the_session() -> None:
    users, sessions, hasher = FakeUsers(), FakeSessions(), FakeHasher()
    await RegisterUserCommand(users=users, hasher=hasher, transaction_manager=FakeTransactionManager()).execute(
        request=_register_request()
    )
    command = LogInCommand(users=users, sessions=sessions, hasher=hasher, transaction_manager=FakeTransactionManager())
    outcome = await command.execute(
        request=LogInRequest(
            email=Email("user@example.com"), password=Password("supersecret"), user_agent="UA", ip_address="1.2.3.4"
        )
    )
    assert isinstance(outcome, LoggedIn)
    stored = sessions.rows[outcome.session_id]
    assert (stored.user_agent, stored.ip_address, stored.expires_at) == ("UA", "1.2.3.4", outcome.expires_at)
    assert users.by_email_map["user@example.com"].registered_at.tzinfo is not None
