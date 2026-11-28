from typing import Protocol

from marketplace.domain.entities.user.user import User
from marketplace.domain.value_objects import Email

__all__ = ["UserRepository"]


class UserRepository(Protocol):
    async def by_id(self, user_id: int) -> User | None: ...

    async def by_email(self, email: Email) -> User | None: ...

    async def is_email_unique(self, email: Email) -> bool: ...

    def add(self, user: User) -> None: ...
