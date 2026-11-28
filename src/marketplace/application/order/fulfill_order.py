from dataclasses import dataclass

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.transaction_manager import (
    TransactionManager,
)
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.domain.entities.seller.repository import SellerRepository
from marketplace.domain.exceptions import EntityNotFound


@dataclass(frozen=True, slots=True)
class FulfillOrderRequest:
    order_id: int
    tracking_number: str | None = None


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

    async def execute(self, data: FulfillOrderRequest) -> None:
        current_user_id = await self._id_provider.get_current_user_id()
        seller = await self._seller_repo.by_user_id(current_user_id)
        order = await self._order_repo.by_id(data.order_id)
        # orders are single-seller (Order.add_item); legacy orders without a seller have no one to ship them
        if order is None or seller is None or order.seller_id is None or order.seller_id != seller.id:
            raise EntityNotFound("order_id", data.order_id)
        order.mark_fulfilled(tracking_number=data.tracking_number)
        await self._tm.commit()
