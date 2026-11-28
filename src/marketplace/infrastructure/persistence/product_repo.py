from collections.abc import Collection
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.domain.entities.product.product import Product
from marketplace.domain.entities.product.repository import ProductRepository
from marketplace.infrastructure.persistence.base_repo import Repository
from marketplace.infrastructure.persistence.tables.products import products_table


class SQLProductRepository(Repository[Product], ProductRepository):
    model = Product

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def by_id(self, product_id: int) -> Product | None:
        return await self._session.get(self.model, product_id)

    async def lock_by_ids(self, product_ids: Collection[int]) -> list[Product]:
        # one id order for every checkout, so two carts never lock the same rows in opposite order
        stmt = (
            select(self.model)
            .where(products_table.c.product_id.in_(sorted(set(product_ids))))
            .order_by(products_table.c.product_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return list((await self._session.scalars(stmt)).all())

    async def list_by_seller(self, seller_id: int) -> list[Product]:
        stmt = select(self.model).where(self.model.owner_id == seller_id)  # type: ignore[arg-type]
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_category(self, category_id: int) -> list[Product]:
        stmt = select(self.model).where(self.model.category_id == category_id)  # type: ignore[arg-type]
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list(
        self,
        category_id: int | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        is_active: bool = True,
        limit: int = 20,
        offset: int = 0,
    ) -> list[Product]:
        stmt = select(self.model).where(self.model.is_active == is_active)  # type: ignore[arg-type]

        if category_id:
            stmt = stmt.where(self.model.category_id == category_id)  # type: ignore[arg-type]
        if min_price is not None:
            stmt = stmt.where(self.model.price >= min_price)  # type: ignore[arg-type]
        if max_price is not None:
            stmt = stmt.where(self.model.price <= max_price)  # type: ignore[arg-type]

        stmt = stmt.limit(limit).offset(offset).order_by(self.model.id)  # type: ignore[arg-type]
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def remove(self, product: Product) -> None:
        await self._session.delete(self.model)
