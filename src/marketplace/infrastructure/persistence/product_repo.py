from collections.abc import Collection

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

    def add(self, product: Product) -> None:
        self._session.add(product)

    async def remove(self, product: Product) -> None:
        await self._session.delete(product)
