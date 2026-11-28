"""Checkout against in-memory ports: the stored order carries the moment of checkout, not a database default.

Written after mutation testing: `created_at=None` and `submit(now=None)` survived, because the columns have a
server default, so a stored order looked the same through HTTP. The order is a domain object first: its times
must be set before it ever reaches a repository.
"""

from collections.abc import Collection
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from marketplace.application.order.checkout_order import (
    CheckedOut,
    CheckoutOrderCommand,
    CheckoutOrderItem,
    CheckoutOrderRequest,
)
from marketplace.domain.entities.order.order import AnyOrder, PendingPaymentOrder
from marketplace.domain.entities.product.product import Product
from marketplace.domain.entities.product.value_objects import ProductName, StockQuantity
from marketplace.domain.value_objects import DiscountPercent, Money, Quantity


class FakeOrders:
    def __init__(self) -> None:
        self.added: list[PendingPaymentOrder] = []

    async def by_id(self, order_id: int, *, for_update: bool = False) -> AnyOrder | None:
        raise AssertionError("not used")

    async def by_transaction_id(self, transaction_id: str) -> AnyOrder | None:
        raise AssertionError("not used")

    def add(self, order: PendingPaymentOrder) -> None:
        order.id = 501  # stands in for Postgres assigning the id on flush
        self.added.append(order)

    async def save(self, order: AnyOrder) -> None:
        raise AssertionError("not used")


class OneProduct:
    def __init__(self) -> None:
        self.product = Product(
            name=ProductName("Kettle"),
            description=None,
            price=Money(Decimal("10.00")),
            discount=DiscountPercent(0),
            stock_quantity=StockQuantity(5),
            owner_id=10,
            category_id=1,
        )
        self.product.id = 7

    async def by_id(self, product_id: int) -> Product | None:
        raise AssertionError("not used")

    async def lock_by_ids(self, product_ids: Collection[int]) -> list[Product]:
        return [self.product] if 7 in product_ids else []

    def add(self, product: Product) -> None:
        raise AssertionError("not used")

    async def remove(self, product: Product) -> None:
        raise AssertionError("not used")


class FakeTransactionManager:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1

    async def flush(self) -> None:
        return None


class Buyer:
    async def get_current_user_id(self) -> int:
        return 1


@pytest.mark.asyncio
async def test_the_stored_order_is_stamped_with_the_moment_of_checkout() -> None:
    orders, products, tm = FakeOrders(), OneProduct(), FakeTransactionManager()
    command = CheckoutOrderCommand(
        order_repo=orders, product_repo=products, transaction_manager=tm, id_provider=Buyer()
    )
    before = datetime.now(UTC)
    outcome = await command.execute(
        request=CheckoutOrderRequest(items=[CheckoutOrderItem(product_id=7, quantity=Quantity(2))])
    )
    after = datetime.now(UTC)
    assert outcome == CheckedOut(order_id=501)
    [order] = orders.added
    assert order.created_at == order.updated_at  # one moment: checkout creates and submits together
    assert order.created_at.tzinfo is UTC and before <= order.created_at <= after
    assert (order.user_id, order.total_amount, products.product.stock_quantity) == (
        1,
        Money(Decimal("20.00")),
        StockQuantity(3),
    )
    assert tm.commits == 1
