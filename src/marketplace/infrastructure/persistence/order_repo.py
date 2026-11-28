from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import class_mapper, selectinload

from marketplace.domain.entities.order.order import Order
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.infrastructure.persistence.base_repo import Repository
from marketplace.infrastructure.persistence.tables.orders import orders_table


class SQLOrderRepository(Repository[Order], OrderRepository):
    model = Order

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def by_id(self, order_id: int, *, for_update: bool = False) -> Order | None:
        items_attr = class_mapper(Order).relationships["items"].class_attribute
        stmt = select(self.model).options(selectinload(items_attr)).where(orders_table.c.order_id == order_id)
        if for_update:
            stmt = stmt.with_for_update(of=orders_table)
        result = await self._session.scalars(stmt)
        return result.first()

    async def by_transaction_id(self, transaction_id: str) -> Order | None:
        stmt = select(self.model).where(orders_table.c.transaction_id == transaction_id)
        result = await self._session.scalars(stmt)
        return result.first()

    def add(self, order: Order) -> None:
        self._session.add(order)
