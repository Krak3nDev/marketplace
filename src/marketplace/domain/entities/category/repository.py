from abc import abstractmethod
from typing import Protocol

from marketplace.domain.entities.category.category import Category


class CategoryRepository(Protocol):
    @abstractmethod
    async def by_id(self, category_id: int) -> Category | None:
        raise NotImplementedError

    @abstractmethod
    async def list(self) -> list[Category]:
        raise NotImplementedError

    @abstractmethod
    def add(self, category: Category) -> None:
        raise NotImplementedError

    @abstractmethod
    async def remove(self, category: Category) -> None:
        raise NotImplementedError
