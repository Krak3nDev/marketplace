from dataclasses import dataclass
from datetime import UTC, datetime

from marketplace.application.common.transaction_manager import TransactionManager, UniqueViolation
from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.repository import UserRepository
from marketplace.domain.entities.user.user import User
from marketplace.domain.entities.user.value_objects import Password
from marketplace.domain.value_objects import Email, PersonName, Phone

__all__ = ["EmailTaken", "RegisterUserCommand", "RegisterUserRequest", "Registered"]


@dataclass(frozen=True, kw_only=True)
class RegisterUserRequest:
    first_name: PersonName
    last_name: PersonName
    email: Email
    password: Password
    phone: Phone


@dataclass(frozen=True, kw_only=True)
class Registered:
    user_id: int


@dataclass(frozen=True, kw_only=True)
class EmailTaken:
    email: Email


class RegisterUserCommand:
    def __init__(
        self, *, users: UserRepository, hasher: PasswordHasher, transaction_manager: TransactionManager
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._transaction_manager = transaction_manager

    async def execute(self, *, request: RegisterUserRequest) -> Registered | EmailTaken:
        # hashed before the first query: no pooled connection waits idle in a transaction during the ~0.2 s hash
        hashed_password = await self._hasher.hash(request.password)
        if not await self._users.is_email_unique(request.email):
            return EmailTaken(email=request.email)
        user = User(
            first_name=request.first_name,
            last_name=request.last_name,
            email=request.email,
            hashed_password=hashed_password,
            phone=request.phone,
            registered_at=datetime.now(UTC),
        )
        self._users.add(user)
        try:
            await self._transaction_manager.flush()
            await self._transaction_manager.commit()
        except UniqueViolation:
            return EmailTaken(email=request.email)  # a parallel registration of this email passed the check too
        return Registered(user_id=user.id)
