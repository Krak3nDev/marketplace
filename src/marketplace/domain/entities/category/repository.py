from typing import Protocol

from marketplace.domain.entities.category.category import Category

__all__ = ["CategoryRepository"]


class CategoryRepository(Protocol):
    async def by_id(self, category_id: int) -> Category | None: ...

    async def ancestor_ids(self, category_id: int) -> list[int]:
        """Ids of every category above this one, from its parent up to the root (in no particular order)."""
        ...

    async def is_in_use(self, category_id: int) -> bool:
        """It has products or child categories (the database would refuse to delete it)."""
        ...

    def add(self, category: Category) -> None: ...

    async def remove(self, category: Category) -> None: ...
