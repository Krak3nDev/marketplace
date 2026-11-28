from typing import TypedDict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.json_shape import json_object
from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.infrastructure.persistence.tables.orders import order_items_table, orders_table
from marketplace.infrastructure.persistence.tables.sellers import seller_profiles_table

__all__ = ["OrderStatusStatsQuery", "OrderStatusStatsView"]


class OrderStatusStatsView(TypedDict):
    """Number of orders per status; keys are the stored status names, 0 when there are none."""

    DRAFT: int
    PENDING_PAYMENT: int
    PAID: int
    FULFILLED: int
    CANCELLED: int


STATUS_STATS = json_object(
    shape=OrderStatusStatsView,
    DRAFT=func.count().filter(orders_table.c.status == OrderStatus.DRAFT),
    PENDING_PAYMENT=func.count().filter(orders_table.c.status == OrderStatus.PENDING_PAYMENT),
    PAID=func.count().filter(orders_table.c.status == OrderStatus.PAID),
    FULFILLED=func.count().filter(orders_table.c.status == OrderStatus.FULFILLED),
    CANCELLED=func.count().filter(orders_table.c.status == OrderStatus.CANCELLED),
)


class OrderStatusStatsQuery:
    """Counts the orders of the current user's shop; a user without a seller profile gets zeros."""

    def __init__(self, *, session: AsyncSession, id_provider: IdProvider) -> None:
        self._session = session
        self._id_provider = id_provider

    async def execute(self) -> OrderStatusStatsView:
        user_id = await self._id_provider.get_current_user_id()
        my_shop = select(seller_profiles_table.c.seller_id).where(seller_profiles_table.c.user_id == user_id)
        sold_by_me = (
            select(order_items_table.c.order_id)
            .where(
                order_items_table.c.order_id == orders_table.c.order_id,
                order_items_table.c.seller_id == my_shop.scalar_subquery(),
            )
            .exists()
        )
        statement = select(STATUS_STATS).where(sold_by_me)
        return (await self._session.scalars(statement)).one()
