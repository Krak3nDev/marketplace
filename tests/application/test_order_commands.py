"""Order commands against in-memory ports: the exact outcome each case returns, and which reads take a row lock.

Written after mutation testing: mutants that emptied an outcome's fields (`order_id=None`) or dropped
`for_update=True` survived, because the HTTP tests only look at the status code.
"""

import logging
from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from marketplace.application.common.payment_provider import PaymentConfirmation
from marketplace.application.common.transaction_manager import UniqueViolation
from marketplace.application.order.cancel_order import (
    Cancelled,
    CancelOrderCommand,
    CancelOrderRequest,
    OrderNotCancellable,
)
from marketplace.application.order.confirm_payment import (
    AmountMismatch,
    ConfirmPaymentCommand,
    ConfirmPaymentRequest,
    OrderNotPayable,
    PaymentAlreadyRecorded,
    PaymentRecorded,
    TransactionUsedElsewhere,
)
from marketplace.application.order.fulfill_order import (
    Fulfilled,
    FulfillOrderCommand,
    FulfillOrderRequest,
    OrderNotShippable,
)
from marketplace.application.order.outcomes import OrderNotFound
from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.domain.entities.order.order import (
    AnyOrder,
    CancelledOrder,
    DraftOrder,
    FulfilledOrder,
    PaidOrder,
    PendingPaymentOrder,
)
from marketplace.domain.entities.order.order_item import OrderItem
from marketplace.domain.entities.product.product import Product
from marketplace.domain.entities.seller.seller import Seller
from marketplace.domain.entities.seller.value_objects import ShopText, StoreName
from marketplace.domain.value_objects import Money, Quantity

T0 = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
BUYER, SELLER_USER, SELLER_ID = 1, 2, 7


@dataclass
class FakeOrders:
    rows: dict[int, AnyOrder] = field(default_factory=dict)
    reads: list[tuple[int, bool]] = field(default_factory=list)
    saved: list[AnyOrder] = field(default_factory=list)

    async def by_id(self, order_id: int, *, for_update: bool = False) -> AnyOrder | None:
        self.reads.append((order_id, for_update))
        return self.rows.get(order_id)

    async def by_transaction_id(self, transaction_id: str) -> AnyOrder | None:
        return next(
            (
                order
                for order in self.rows.values()
                if isinstance(order, PaidOrder | FulfilledOrder) and order.transaction_id == transaction_id
            ),
            None,
        )

    def add(self, order: PendingPaymentOrder) -> None:
        raise AssertionError("not used")

    async def save(self, order: AnyOrder) -> None:
        self.saved.append(order)
        self.rows[order.id] = order


class FakeTransactionManager:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1

    async def flush(self) -> None:
        return None


@dataclass(frozen=True)
class FixedUser:
    user_id: int

    async def get_current_user_id(self) -> int:
        return self.user_id


@dataclass(frozen=True)
class FixedPayment:
    confirmation: PaymentConfirmation

    def verify_notification(self, *, body: bytes, signature: str | None) -> PaymentConfirmation:
        return self.confirmation


class NoProducts:
    async def lock_by_ids(self, product_ids: Collection[int]) -> list[Product]:
        return []


class OneSeller:
    async def by_id(self, seller_id: int) -> Seller | None:
        raise AssertionError("not used")

    async def by_user_id(self, user_id: int) -> Seller | None:
        if user_id != SELLER_USER:
            return None
        text = ShopText("-")
        seller = Seller(
            user_id=SELLER_USER, store_name=StoreName("S"), contact_info=text, return_policy=text, delivery_terms=text
        )
        seller.id = SELLER_ID
        return seller

    def add(self, seller: Seller) -> None:
        raise AssertionError("not used")


def _pending(order_id: int = 42, price: str = "5.00") -> PendingPaymentOrder:
    draft = DraftOrder(user_id=BUYER, items=[], created_at=T0, updated_at=T0)
    draft.add_item(
        OrderItem(
            product_id=1,  # NoProducts: nothing to lock, so no stock to give back
            quantity=Quantity(1),
            price_at_purchase=Money(Decimal(price)),
            title="X",
            seller_id=SELLER_ID,
        )
    )
    pending = draft.submit(now=T0)
    assert isinstance(pending, PendingPaymentOrder)
    pending.id = order_id
    return pending


def _paid(order_id: int = 42, transaction_id: str = "tx-1") -> PaidOrder:
    paid = _pending(order_id).pay(transaction_id=transaction_id, amount=Money(Decimal("5.00")), now=T0)
    assert isinstance(paid, PaidOrder)
    return paid


async def _confirm(
    orders: FakeOrders, *, order_id: int = 42, transaction_id: str = "tx-1", amount: str = "5.00"
) -> object:
    command = ConfirmPaymentCommand(
        payment_provider=FixedPayment(PaymentConfirmation(order_id, transaction_id, Money(Decimal(amount)))),
        order_repo=orders,
        transaction_manager=FakeTransactionManager(),
    )
    return await command.execute(request=ConfirmPaymentRequest(body=b"{}", signature="sig"))


@pytest.mark.asyncio
async def test_payment_is_recorded_under_a_row_lock() -> None:
    orders = FakeOrders({42: _pending()})
    assert await _confirm(orders) == PaymentRecorded(order_id=42)
    assert orders.reads == [(42, True)]
    [paid] = orders.saved
    assert isinstance(paid, PaidOrder) and (paid.transaction_id, paid.paid_at.tzinfo) == ("tx-1", UTC)


@pytest.mark.asyncio
async def test_every_payment_outcome_names_what_it_is_about() -> None:
    assert await _confirm(FakeOrders(), order_id=9) == OrderNotFound(order_id=9)
    assert await _confirm(FakeOrders({42: _paid()})) == PaymentAlreadyRecorded(order_id=42)
    assert await _confirm(FakeOrders({42: _pending()}), amount="4.00") == AmountMismatch(
        order_id=42, expected=Money(Decimal("5.00")), paid=Money(Decimal("4.00"))
    )
    elsewhere = FakeOrders({42: _pending(), 43: _paid(43, "tx-1")})
    assert await _confirm(elsewhere) == TransactionUsedElsewhere(transaction_id="tx-1")
    assert elsewhere.saved == []
    cancelled = FakeOrders({42: _pending().cancel(now=T0)})
    assert await _confirm(cancelled) == OrderNotPayable(order_id=42, status=OrderStatus.CANCELLED)
    paid_by_other = FakeOrders({42: _paid(42, "tx-other"), 43: _paid(43, "tx-1")})
    assert await _confirm(paid_by_other) == TransactionUsedElsewhere(transaction_id="tx-1")


async def _cancel(orders: FakeOrders, user_id: int = BUYER, order_id: int = 42) -> object:
    command = CancelOrderCommand(
        order_repo=orders,
        product_repo=NoProducts(),  # type: ignore[arg-type]
        transaction_manager=FakeTransactionManager(),
        id_provider=FixedUser(user_id),
    )
    return await command.execute(request=CancelOrderRequest(order_id=order_id))


@pytest.mark.asyncio
async def test_cancel_outcomes_and_lock() -> None:
    orders = FakeOrders({42: _pending()})
    assert await _cancel(orders) == Cancelled(order_id=42)
    assert orders.reads == [(42, True)]
    [cancelled] = orders.saved
    assert isinstance(cancelled, CancelledOrder) and cancelled.cancelled_at.tzinfo == UTC
    assert await _cancel(FakeOrders({42: _paid()})) == OrderNotCancellable(order_id=42, status=OrderStatus.PAID)
    assert await _cancel(FakeOrders({42: _pending()}), user_id=99) == OrderNotFound(order_id=42)


async def _fulfil(orders: FakeOrders, user_id: int = SELLER_USER) -> object:
    command = FulfillOrderCommand(
        order_repo=orders,
        seller_repo=OneSeller(),
        transaction_manager=FakeTransactionManager(),
        id_provider=FixedUser(user_id),
    )
    return await command.execute(request=FulfillOrderRequest(order_id=42, tracking_number="TRK"))


@pytest.mark.asyncio
async def test_fulfil_outcomes() -> None:
    orders = FakeOrders({42: _paid()})
    assert await _fulfil(orders) == Fulfilled(order_id=42)
    assert orders.reads == [(42, True)]  # the order row is locked until commit, as in pay and cancel
    [shipped] = orders.saved
    assert isinstance(shipped, FulfilledOrder) and (shipped.tracking_number, shipped.shipped_at.tzinfo) == ("TRK", UTC)
    assert await _fulfil(FakeOrders({42: _pending()})) == OrderNotShippable(
        order_id=42, status=OrderStatus.PENDING_PAYMENT
    )
    assert await _fulfil(FakeOrders({42: _paid()}), user_id=BUYER) == OrderNotFound(order_id=42)


# ---------- the business log lines (Task 2): what an operator searches for by business-process id ----------


def _business_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name.startswith("marketplace.application.order")]


@pytest.mark.asyncio
async def test_each_order_transition_logs_what_happened_to_which_order(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="marketplace.application.order")
    await _confirm(FakeOrders({42: _pending()}))
    await _fulfil(FakeOrders({42: _paid()}))
    await _cancel(FakeOrders({42: _pending()}))
    assert _business_lines(caplog) == [
        "payment recorded for order 42: 5.00",
        "order 42 shipped",
        "order 42 cancelled, stock returned",
    ]


@pytest.mark.asyncio
async def test_a_lost_race_for_the_transaction_id_is_told_as_used_elsewhere() -> None:
    class RacingOrders(FakeOrders):
        async def save(self, order: AnyOrder) -> None:  # another order committed this id between check and write
            raise UniqueViolation("uq_orders_transaction_id")

    orders = RacingOrders({42: _pending()})
    assert await _confirm(orders, transaction_id="tx-raced") == TransactionUsedElsewhere(transaction_id="tx-raced")


def test_a_unique_violation_names_its_constraint_only() -> None:
    error = UniqueViolation("uq_users_email")
    assert (error.constraint, str(error)) == ("uq_users_email", "uq_users_email")
