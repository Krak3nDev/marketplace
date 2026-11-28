from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.domain.entities.seller.repository import SellerRepository
from marketplace.domain.entities.seller.seller import Seller
from marketplace.infrastructure.persistence.tables.sellers import seller_profiles_table

__all__ = ["SQLSellerRepository"]


class SQLSellerRepository(SellerRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def by_id(self, seller_id: int) -> Seller | None:
        found: Seller | None = await self._session.get(Seller, seller_id)
        return found

    async def by_user_id(self, user_id: int) -> Seller | None:
        statement = select(Seller).where(seller_profiles_table.c.user_id == user_id)
        found: Seller | None = (await self._session.scalars(statement)).first()
        return found

    def add(self, seller: Seller) -> None:
        self._session.add(seller)
