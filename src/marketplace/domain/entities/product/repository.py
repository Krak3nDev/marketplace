from abc import abstractmethod
from collections.abc import Collection
from decimal import Decimal
from typing import Protocol

from marketplace.domain.entities.product.product import Product


class ProductRepository(Protocol):
    @abstractmethod
    async def by_id(self, product_id: int) -> Product | None:
        raise NotImplementedError

    @abstractmethod
    async def lock_by_ids(self, product_ids: Collection[int]) -> list[Product]:
        """Products with these ids, row-locked until commit (stock changes), in id order; missing ids are skipped."""
        raise NotImplementedError

    @abstractmethod
    async def list_by_seller(self, seller_id: int) -> list[Product]:
        raise NotImplementedError

    @abstractmethod
    async def list_by_category(self, category_id: int) -> list[Product]:
        raise NotImplementedError

    @abstractmethod
    async def list(
        self,
        category_id: int | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        is_active: bool = True,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Product]:
        raise NotImplementedError

    @abstractmethod
    def add(self, product: Product) -> None:
        raise NotImplementedError

    @abstractmethod
    async def remove(self, product: Product) -> None:
        raise NotImplementedError
