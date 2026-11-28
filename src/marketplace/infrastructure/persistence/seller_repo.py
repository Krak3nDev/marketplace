from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.domain.entities.seller.repository import SellerRepository
from marketplace.domain.entities.seller.seller import Seller
from marketplace.infrastructure.persistence.base_repo import Repository


class SQLSellerRepository(Repository[Seller], SellerRepository):
    model = Seller

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def by_id(self, seller_id: int) -> Seller | None:
        seller: Seller | None = await self._session.get(self.model, seller_id)
        return seller

    async def by_user_id(self, user_id: int) -> Seller | None:
        stmt = select(self.model).where(
            self.model.user_id == user_id  # type: ignore[arg-type]
        )
        seller: Seller | None = await self._session.scalar(stmt)
        return seller

    async def list(self, limit: int = 20, offset: int = 0) -> list[Seller]:
        stmt = select(self.model).limit(limit).offset(offset)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def is_user_id_unique(self, user_id: int) -> bool:
        stmt = select(self.model).where(
            self.model.user_id == user_id  # type: ignore[arg-type]
        )
        return (await self._session.scalar(stmt)) is None
