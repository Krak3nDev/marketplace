import logging
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Iterable

from marketplace.application.common.id_provider import IdProvider
from marketplace.application.common.transaction_manager import (
    TransactionManager,
)
from marketplace.domain.entities.order.order import DraftOrder, EmptyOrder
from marketplace.domain.entities.order.order_item import OrderItem
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.domain.entities.product.repository import ProductRepository
from marketplace.domain.exceptions import DomainError, EntityNotFound
from marketplace.domain.value_objects import Quantity

logger = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class CheckoutOrderItem:
    """What the buyer chooses; price and title always come from the catalog."""

    product_id: int
    quantity: Quantity


@dataclass(frozen=True, kw_only=True)
class CheckoutOrderRequest:
    items: Iterable[CheckoutOrderItem]


@dataclass(frozen=True, kw_only=True)
class CheckedOut:
    order_id: int


class CheckoutOrderCommand:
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

    async def execute(self, *, request: CheckoutOrderRequest) -> CheckedOut:
        lines = list(request.items)
        if not lines:
            raise DomainError("Order must contain at least one item")

        user_id = await self._id_provider.get_current_user_id()
        products = {
            product.id: product for product in await self._product_repo.lock_by_ids([line.product_id for line in lines])
        }

        now = datetime.now(UTC)
        draft = DraftOrder(user_id=user_id, items=[], created_at=now, updated_at=now)
        reserved: Counter[int] = Counter()
        for line in lines:
            product = products.get(line.product_id)
            if product is None:
                raise EntityNotFound("product_id", line.product_id)
            if not product.is_purchasable:
                raise DomainError(f"Product {product.id} is not available")
            draft.add_item(
                OrderItem(
                    product_id=product.id,
                    quantity=line.quantity,
                    price_at_purchase=product.sale_price,
                    title=product.name.value,
                    seller_id=product.owner_id,
                )
            )
            reserved[product.id] += line.quantity.value

        # stock is reserved now (rows are locked) and given back on cancel; a product listed twice counts in total
        for product_id, quantity in reserved.items():
            products[product_id].take_from_stock(Quantity(quantity))

        order = draft.submit(now=now)
        if isinstance(order, EmptyOrder):  # unreachable: an empty request returned above
            raise DomainError("Order must contain at least one item")
        self._order_repo.add(order)
        logger.info("checkout: %d line(s), total %s, waiting for payment", len(order.items), order.total_amount)
        await self._tm.commit()
        return CheckedOut(order_id=order.id)
