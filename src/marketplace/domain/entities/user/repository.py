from abc import abstractmethod
from typing import Protocol

from marketplace.domain.entities.user.user import User


class UserRepository(Protocol):
    @abstractmethod
    async def by_id(self, user_id: int) -> User | None:
        raise NotImplementedError

    @abstractmethod
    async def is_email_unique(self, email: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def add(self, user: User) -> None:
        raise NotImplementedError
