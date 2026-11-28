from typing import TypedDict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.json_shape import json_object
from marketplace.application.seller.current_shop import CurrentShopQuery
from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import AccessDeniedException
from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.infrastructure.persistence.tables.orders import order_items_table, orders_table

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
    """Counts the orders of the current user's shop; 403 for a user who is not a seller."""

    def __init__(self, *, session: AsyncSession, current_shop: CurrentShopQuery) -> None:
        self._session = session
        self._current_shop = current_shop

    async def execute(self) -> OrderStatusStatsView:
        shop = await self._current_shop.execute()
        if shop is None:
            raise AccessDeniedException(code=ErrorCode.APP_NOT_A_SELLER, message="Only sellers see shop statistics")
        sold_by_me = (
            select(order_items_table.c.order_id)
            .where(
                order_items_table.c.order_id == orders_table.c.order_id,
                order_items_table.c.seller_id == shop["seller_id"],
            )
            .exists()
        )
        statement = select(STATUS_STATS).where(sold_by_me)
        return (await self._session.scalars(statement)).one()
