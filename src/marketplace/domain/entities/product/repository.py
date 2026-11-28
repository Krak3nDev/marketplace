from collections.abc import Collection
from typing import Protocol

from marketplace.domain.entities.product.product import Product

__all__ = ["ProductRepository"]


class ProductRepository(Protocol):
    async def by_id(self, product_id: int) -> Product | None: ...

    async def lock_by_ids(self, product_ids: Collection[int]) -> list[Product]:
        """Products with these ids, row-locked until commit (stock changes), in id order; missing ids are skipped."""
        ...

    def add(self, product: Product) -> None: ...

    async def remove(self, product: Product) -> None: ...
