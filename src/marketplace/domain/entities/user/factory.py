from dataclasses import dataclass
from datetime import datetime, timezone

from marketplace.application.common.transaction_manager import (
    TransactionManager,
)
from marketplace.domain.entities.user.hasher import PasswordHasher
from marketplace.domain.entities.user.repository import UserRepository
from marketplace.domain.entities.user.user import User
from marketplace.domain.entities.user.value_objects import Password
from marketplace.domain.exceptions import DomainError
from marketplace.domain.value_objects import Email, PersonName, Phone


@dataclass(frozen=True, slots=True)
class CreateUserRequest:
    first_name: str
    last_name: str
    email: str
    password: str
    phone: str


class UserFactory:
    def __init__(
        self,
        user_repository: UserRepository,
        hasher: PasswordHasher,
        transaction_manager: TransactionManager,
    ) -> None:
        self._user_repository = user_repository
        self._hasher = hasher
        self._transaction_manager = transaction_manager

    async def create(self, data: CreateUserRequest) -> User:
        first_name = PersonName(data.first_name)
        last_name = PersonName(data.last_name)
        email = Email(data.email)
        password = Password(data.password)
        phone = Phone(data.phone)

        is_email_unique = await self._user_repository.is_email_unique(email.value)

        if not is_email_unique:
            raise DomainError("Email already exists")

        hashed_password = self._hasher.hash(password.value)

        user = User(
            first_name=first_name,
            last_name=last_name,
            email=email,
            hashed_password=hashed_password,
            phone=phone,
            registered_at=datetime.now(timezone.utc),
        )

        self._user_repository.add(user)

        await self._transaction_manager.flush()

        return user
