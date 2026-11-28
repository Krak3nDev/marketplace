"""No pooled connection waits idle in a transaction while a password is hashed (Task 5, after-x3 evidence).

The hash takes ~0.2 s; at 3x the load, logins holding their read transaction during it left 20 of 20 pooled
connections "idle in transaction". The commands are checked by the order of what they ask the ports for.
"""

import pytest

from marketplace.application.user.log_in import InvalidCredentials, LoggedIn, LogInCommand, LogInRequest
from marketplace.application.user.register import EmailTaken, Registered, RegisterUserCommand
from marketplace.domain.entities.user.user import User
from marketplace.domain.entities.user.value_objects import Password, PasswordHash
from marketplace.domain.value_objects import Email
from tests.application.test_user_commands import FakeSessions, FakeUsers, _register_request


class Journal:
    def __init__(self) -> None:
        self.events: list[str] = []


class JournalTransactions:
    def __init__(self, journal: Journal) -> None:
        self._journal = journal

    async def commit(self) -> None:
        self._journal.events.append("commit")

    async def flush(self) -> None:
        self._journal.events.append("flush")


class JournalHasher:
    def __init__(self, journal: Journal) -> None:
        self._journal = journal

    async def hash(self, password: Password) -> PasswordHash:
        self._journal.events.append("hash")
        return PasswordHash(f"hashed:{password.value}")

    async def verify(self, password: Password, password_hash: PasswordHash) -> bool:
        self._journal.events.append("verify")
        return password_hash.value == f"hashed:{password.value}"


class JournalUsers(FakeUsers):
    def __init__(self, journal: Journal) -> None:
        super().__init__()
        self._journal = journal

    async def by_email(self, email: Email) -> User | None:
        self._journal.events.append("read user")
        return await super().by_email(email)

    async def is_email_unique(self, email: Email) -> bool:
        self._journal.events.append("check email")
        return await super().is_email_unique(email)


@pytest.mark.asyncio
async def test_log_in_ends_the_read_before_the_hash_check() -> None:
    journal = Journal()
    users = JournalUsers(journal)
    register = RegisterUserCommand(
        users=users, hasher=JournalHasher(journal), transaction_manager=JournalTransactions(journal)
    )
    await register.execute(request=_register_request())
    journal.events.clear()
    command = LogInCommand(
        users=users,
        sessions=FakeSessions(),
        hasher=JournalHasher(journal),
        transaction_manager=JournalTransactions(journal),
    )

    def request(password: str) -> LogInRequest:
        return LogInRequest(
            email=Email("user@example.com"), password=Password(password), user_agent=None, ip_address=None
        )

    assert isinstance(await command.execute(request=request("supersecret")), LoggedIn)
    assert journal.events == ["read user", "commit", "verify", "commit"]
    journal.events.clear()
    assert await command.execute(request=request("wrong-password")) == InvalidCredentials()
    assert journal.events == ["read user", "commit", "verify"]


@pytest.mark.asyncio
async def test_register_hashes_before_its_first_query() -> None:
    journal = Journal()
    command = RegisterUserCommand(
        users=JournalUsers(journal), hasher=JournalHasher(journal), transaction_manager=JournalTransactions(journal)
    )

    assert await command.execute(request=_register_request()) == Registered(user_id=1)
    assert journal.events == ["hash", "check email", "flush", "commit"]
    journal.events.clear()
    assert await command.execute(request=_register_request()) == EmailTaken(email=Email("user@example.com"))
    assert journal.events == ["hash", "check email"]
