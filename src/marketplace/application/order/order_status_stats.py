from dataclasses import dataclass
from typing import TypedDict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.json_shape import json_object
from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.infrastructure.persistence.tables.orders import orders_table

__all__ = ["OrderStatusStatsQuery", "OrderStatusStatsRequest", "OrderStatusStatsView"]


@dataclass(frozen=True, kw_only=True)
class OrderStatusStatsRequest:
    """No parameters yet."""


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
    def __init__(self, *, session: AsyncSession) -> None:
        self._session = session

    async def execute(self, *, request: OrderStatusStatsRequest) -> OrderStatusStatsView:
        return (await self._session.scalars(select(STATUS_STATS))).one()
