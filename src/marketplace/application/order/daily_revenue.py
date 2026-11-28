from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Final, TypedDict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from marketplace.application.common.json_shape import json_object
from marketplace.application.seller.current_shop import CurrentShopQuery
from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import AccessDeniedException, InvalidValue
from marketplace.infrastructure.persistence.tables.orders import order_items_table, orders_table

__all__ = ["DailyRevenueQuery", "DailyRevenueRequest", "DailyRevenueView", "ReportDays"]

MAX_REPORT_DAYS: Final = 365


@dataclass(frozen=True, slots=True)
class ReportDays:
    """How many days back a report looks: 1-365."""

    value: int

    def __post_init__(self) -> None:
        if not 1 <= self.value <= MAX_REPORT_DAYS:
            raise InvalidValue(
                code=ErrorCode.APP_REPORT_DAYS_INVALID, message=f"days must be between 1 and {MAX_REPORT_DAYS}"
            )


@dataclass(frozen=True, kw_only=True)
class DailyRevenueRequest:
    days: ReportDays


class DailyRevenueView(TypedDict):
    day: str
    revenue: float
    orders: int


class DailyRevenueQuery:
    """Revenue of the current user's shop from its paid order lines; 403 for a user who is not a seller."""

    def __init__(self, *, session: AsyncSession, current_shop: CurrentShopQuery) -> None:
        self._session = session
        self._current_shop = current_shop

    async def execute(self, *, request: DailyRevenueRequest) -> list[DailyRevenueView]:
        shop = await self._current_shop.execute()
        if shop is None:
            raise AccessDeniedException(code=ErrorCode.APP_NOT_A_SELLER, message="Only sellers see shop statistics")
        since = datetime.now(timezone.utc) - timedelta(days=request.days.value)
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
                order_items_table.c.seller_id == shop["seller_id"],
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
