from dataclasses import dataclass
from typing import TypedDict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.json_shape import json_object
from marketplace.infrastructure.persistence.tables.orders import order_items_table, orders_table

__all__ = ["ListMyOrdersQuery", "ListMyOrdersRequest", "MyOrderView"]


@dataclass(frozen=True, kw_only=True)
class ListMyOrdersRequest:
    """No parameters: the orders of the signed-in user."""


class MyOrderView(TypedDict):
    id: int
    status: str
    created_at: str
    updated_at: str
    total_amount: float
    items_count: int


ORDER_TOTALS = (
    select(
        orders_table.c.order_id,
        orders_table.c.user_id,
        orders_table.c.status,
        orders_table.c.created_at,
        orders_table.c.updated_at,
        func.coalesce(func.sum(order_items_table.c.price_at_purchase * order_items_table.c.quantity), 0).label(
            "total_amount"
        ),
        func.coalesce(func.sum(order_items_table.c.quantity), 0).label("items_count"),
    )
    .select_from(orders_table.outerjoin(order_items_table, order_items_table.c.order_id == orders_table.c.order_id))
    .group_by(orders_table.c.order_id)
    .subquery("order_totals")
)

MY_ORDER = json_object(
    shape=MyOrderView,
    id=ORDER_TOTALS.c.order_id,
    status=ORDER_TOTALS.c.status,
    created_at=ORDER_TOTALS.c.created_at,
    updated_at=ORDER_TOTALS.c.updated_at,
    total_amount=ORDER_TOTALS.c.total_amount,
    items_count=ORDER_TOTALS.c.items_count,
)


class ListMyOrdersQuery:
    def __init__(self, *, session: AsyncSession, id_provider: IdProvider) -> None:
        self._session = session
        self._id_provider = id_provider

    async def execute(self, *, request: ListMyOrdersRequest) -> list[MyOrderView]:
        user_id = await self._id_provider.get_current_user_id()
        statement = select(MY_ORDER).where(ORDER_TOTALS.c.user_id == user_id).order_by(ORDER_TOTALS.c.created_at.desc())
        return list((await self._session.scalars(statement)).all())
