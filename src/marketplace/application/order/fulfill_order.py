import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import assert_never

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.transaction_manager import (
    TransactionManager,
)
from marketplace.application.order.outcomes import OrderNotFound
from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.domain.entities.order.order import (
    CancelledOrder,
    DraftOrder,
    FulfilledOrder,
    PaidOrder,
    PendingPaymentOrder,
)
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.domain.entities.seller.repository import SellerRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class FulfillOrderRequest:
    order_id: int
    tracking_number: str | None = None


@dataclass(frozen=True, kw_only=True)
class Fulfilled:
    order_id: int


@dataclass(frozen=True, kw_only=True)
class OrderNotShippable:
    """Only a paid order can be shipped."""

    order_id: int
    status: OrderStatus


class FulfillOrderCommand:
    """Only the seller of the order's products ships it; for anyone else the order does not exist."""

    def __init__(
        self,
        order_repo: OrderRepository,
        seller_repo: SellerRepository,
        transaction_manager: TransactionManager,
        id_provider: IdProvider,
    ) -> None:
        self._order_repo = order_repo
        self._seller_repo = seller_repo
        self._tm = transaction_manager
        self._id_provider = id_provider

    async def execute(self, *, request: FulfillOrderRequest) -> Fulfilled | OrderNotFound | OrderNotShippable:
        current_user_id = await self._id_provider.get_current_user_id()
        seller = await self._seller_repo.by_user_id(current_user_id)
        # locked like pay and cancel: two fulfils at once would otherwise both ship, the second overwriting the first
        order = await self._order_repo.by_id(request.order_id, for_update=True)
        # orders are single-seller (Order.add_item); legacy orders without a seller have no one to ship them
        if order is None or seller is None or order.seller_id is None or order.seller_id != seller.id:
            return OrderNotFound(order_id=request.order_id)
        match order:
            case PaidOrder():
                await self._order_repo.save(order.ship(tracking_number=request.tracking_number, now=datetime.now(UTC)))
                logger.info("order %s shipped", order.id)
                await self._tm.commit()
                return Fulfilled(order_id=order.id)
            case DraftOrder() | PendingPaymentOrder() | FulfilledOrder() | CancelledOrder():
                return OrderNotShippable(order_id=order.id, status=order.STATUS)
            case _:
                assert_never(order)
