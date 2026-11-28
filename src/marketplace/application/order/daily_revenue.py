from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import TypedDict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.json_shape import json_object
from marketplace.infrastructure.persistence.tables.orders import order_items_table, orders_table
from marketplace.infrastructure.persistence.tables.sellers import seller_profiles_table

__all__ = ["DailyRevenueQuery", "DailyRevenueRequest", "DailyRevenueView"]


@dataclass(frozen=True, kw_only=True)
class DailyRevenueRequest:
    days: int = 30


class DailyRevenueView(TypedDict):
    day: str
    revenue: float
    orders: int


class DailyRevenueQuery:
    """Revenue of the current user's shop from its paid order lines; empty for a user who is not a seller."""

    def __init__(self, *, session: AsyncSession, id_provider: IdProvider) -> None:
        self._session = session
        self._id_provider = id_provider

    async def execute(self, *, request: DailyRevenueRequest) -> list[DailyRevenueView]:
        user_id = await self._id_provider.get_current_user_id()
        my_shop = select(seller_profiles_table.c.seller_id).where(seller_profiles_table.c.user_id == user_id)
        since = datetime.now(timezone.utc) - timedelta(days=request.days)
        day = func.date_trunc("day", orders_table.c.paid_at)
        daily = (
            select(
                day.label("day"),
                func.sum(order_items_table.c.price_at_purchase * order_items_table.c.quantity).label("revenue"),
                func.count(orders_table.c.order_id.distinct()).label("orders"),
            )
            .select_from(orders_table.join(order_items_table, order_items_table.c.order_id == orders_table.c.order_id))
            .where(
                orders_table.c.paid_at.is_not(None),
                orders_table.c.paid_at >= since,
                order_items_table.c.seller_id == my_shop.scalar_subquery(),
            )
            .group_by(day)
            .subquery("daily")
        )
        statement = select(
            json_object(
                shape=DailyRevenueView,
                day=func.to_char(daily.c.day, "YYYY-MM-DD"),
                revenue=daily.c.revenue,
                orders=daily.c.orders,
            )
        ).order_by(daily.c.day.desc())
        return list((await self._session.scalars(statement)).all())
