from typing import Protocol

from marketplace.domain.entities.seller.seller import Seller

__all__ = ["SellerRepository"]


class SellerRepository(Protocol):
    async def by_id(self, seller_id: int) -> Seller | None: ...

    async def by_user_id(self, user_id: int) -> Seller | None: ...

    def add(self, seller: Seller) -> None: ...
