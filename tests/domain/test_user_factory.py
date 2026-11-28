import pytest

from marketplace.application.common.transaction_manager import (
    TransactionManager,
)
from marketplace.domain.entities.user.factory import (
    CreateUserRequest,
    UserFactory,
)
from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.repository import UserRepository
from marketplace.domain.entities.user.user import User
from marketplace.domain.exceptions import DomainError


class FakeHasher(PasswordHasher):
    def hash(self, password: str) -> str:
        return f"hashed:{password}"

    def verify(self, password: str, hashed_password: str) -> bool:
        return hashed_password == f"hashed:{password}"


class FakeTransactionManager(TransactionManager):
    async def commit(self) -> None:
        return None

    async def flush(self) -> None:
        return None


class FakeUserRepository(UserRepository):
    def __init__(self) -> None:
        self._by_email: dict[str, User] = {}
        self._by_id: dict[int, User] = {}
        self._seq = 1

    async def by_id(self, user_id: int) -> User | None:
        return self._by_id.get(user_id)

    async def is_email_unique(self, email: str) -> bool:
        return email not in self._by_email

    def add(self, user: User) -> None:
        # stands in for Postgres assigning the autoincrement id on flush
        user.id = self._seq
        self._seq += 1
        self._by_id[user.id] = user
        self._by_email[user.email.value] = user


@pytest.mark.asyncio
async def test_create_user_success() -> None:
    repo = FakeUserRepository()
    factory = UserFactory(repo, FakeHasher(), FakeTransactionManager())
    req = CreateUserRequest(
        first_name="John",
        last_name="Doe",
        email="user@example.com",
        password="supersecret",
        phone="+380501112233",
    )

    user = await factory.create(req)

    assert user.id == 1
    assert user.email.value == "user@example.com"
    assert user.hashed_password == "hashed:supersecret"
    assert repo._by_email["user@example.com"] is user


@pytest.mark.asyncio
async def test_duplicate_email_raises_domain_error() -> None:
    repo = FakeUserRepository()
    factory = UserFactory(repo, FakeHasher(), FakeTransactionManager())
    req = CreateUserRequest(
        first_name="John",
        last_name="Doe",
        email="user@example.com",
        password="supersecret",
        phone="+380501112233",
    )

    await factory.create(req)

    with pytest.raises(DomainError):
        await factory.create(req)
