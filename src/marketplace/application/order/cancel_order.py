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
from marketplace.domain.entities.product.repository import ProductRepository
from marketplace.domain.value_objects import Quantity

logger = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class CancelOrderRequest:
    order_id: int


@dataclass(frozen=True, kw_only=True)
class Cancelled:
    order_id: int


@dataclass(frozen=True, kw_only=True)
class OrderNotCancellable:
    """Paid, shipped or already cancelled orders cannot be cancelled."""

    order_id: int
    status: OrderStatus


class CancelOrderCommand:
    def __init__(
        self,
        order_repo: OrderRepository,
        product_repo: ProductRepository,
        transaction_manager: TransactionManager,
        id_provider: IdProvider,
    ) -> None:
        self._order_repo = order_repo
        self._product_repo = product_repo
        self._tm = transaction_manager
        self._id_provider = id_provider

    async def execute(self, *, request: CancelOrderRequest) -> Cancelled | OrderNotFound | OrderNotCancellable:
        current_user_id = await self._id_provider.get_current_user_id()
        # locked like the payment webhook: a cancel racing a payment (or another cancel) waits and sees its result
        order = await self._order_repo.by_id(request.order_id, for_update=True)
        # someone else's order answers exactly like a missing one, so ids cannot be probed
        if order is None or order.user_id != current_user_id:
            return OrderNotFound(order_id=request.order_id)
        match order:
            case DraftOrder() | PendingPaymentOrder():
                await self._order_repo.save(order.cancel(now=datetime.now(UTC)))
                logger.info("order %s cancelled, stock returned", order.id)
                # give back the stock checkout reserved; legacy lines (no seller) never reserved any
                reserved = {item.product_id: item.quantity.value for item in order.items if item.seller_id is not None}
                for product in await self._product_repo.lock_by_ids([pid for pid in reserved if pid is not None]):
                    product.return_to_stock(Quantity(reserved[product.id]))
                await self._tm.commit()
                return Cancelled(order_id=order.id)
            case PaidOrder() | FulfilledOrder() | CancelledOrder():
                return OrderNotCancellable(order_id=order.id, status=order.STATUS)
            case _:
                assert_never(order)
