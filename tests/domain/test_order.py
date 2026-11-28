from datetime import datetime, timezone
from decimal import Decimal

import pytest

from marketplace.domain.entities.order.enums import (
    DeliveryStatus,
    OrderStatus,
    PaymentStatus,
)
from marketplace.domain.entities.order.order import Order
from marketplace.domain.entities.order.order_item import OrderItem
from marketplace.domain.exceptions import DomainError, InvalidValue


def make_order(user_id: int = 1) -> Order:
    return Order(user_id=user_id)


def test_add_item_merges_same_product_and_updates_total() -> None:
    order = make_order()
    order.add_item(
        OrderItem(
            product_id=10,
            quantity=1,
            price_at_purchase=Decimal("5.00"),
            title="A",
        )
    )
    order.add_item(
        OrderItem(
            product_id=10,
            quantity=2,
            price_at_purchase=Decimal("5.00"),
            title="A",
        )
    )

    assert len(order.items) == 1
    item = order.items[0]
    assert item.quantity == 3
    assert order.total_amount == Decimal("15.00")


def test_submit_requires_items() -> None:
    order = make_order()
    with pytest.raises(DomainError):
        order.submit()


def test_submit_sets_status_pending_payment() -> None:
    order = make_order()
    order.add_item(
        OrderItem(
            product_id=1,
            quantity=1,
            price_at_purchase=Decimal("2.50"),
            title="X",
        )
    )

    order.submit()

    assert order.status == OrderStatus.PENDING_PAYMENT


def test_mark_paid_sets_payment_info_and_status() -> None:
    order = make_order()
    order.add_item(
        OrderItem(
            product_id=1,
            quantity=1,
            price_at_purchase=Decimal("2.50"),
            title="X",
        )
    )
    order.submit()

    before = datetime.now(timezone.utc)
    order.mark_paid("txn-123", amount=Decimal("2.50"))
    after = datetime.now(timezone.utc)

    assert order.status == OrderStatus.PAID
    assert order.payment.status == PaymentStatus.PAID
    assert order.payment.transaction_id == "txn-123"
    assert order.payment.paid_at is not None
    assert before <= order.payment.paid_at <= after


def test_mark_fulfilled_only_when_paid() -> None:
    order = make_order()
    order.add_item(
        OrderItem(
            product_id=1,
            quantity=1,
            price_at_purchase=Decimal("2.50"),
            title="X",
        )
    )
    order.submit()

    with pytest.raises(DomainError):
        order.mark_fulfilled()

    order.mark_paid("txn-123", amount=Decimal("2.50"))
    order.mark_fulfilled()

    assert order.status == OrderStatus.FULFILLED
    assert order.delivery.status == DeliveryStatus.SHIPPED


def test_add_item_after_paid_disallowed() -> None:
    order = make_order()
    order.add_item(
        OrderItem(
            product_id=1,
            quantity=1,
            price_at_purchase=Decimal("2.50"),
            title="X",
        )
    )
    order.submit()
    order.mark_paid("txn-123", amount=Decimal("2.50"))

    with pytest.raises(DomainError):
        order.add_item(
            OrderItem(
                product_id=2,
                quantity=1,
                price_at_purchase=Decimal("1.00"),
                title="Y",
            )
        )


def test_cancel_after_paid_forbidden() -> None:
    order = make_order()
    order.add_item(
        OrderItem(
            product_id=1,
            quantity=1,
            price_at_purchase=Decimal("2.50"),
            title="X",
        )
    )
    order.submit()
    order.mark_paid("txn-123", amount=Decimal("2.50"))

    with pytest.raises(DomainError):
        order.cancel()


def test_order_holds_products_of_one_seller() -> None:
    order = make_order()
    order.add_item(OrderItem(product_id=1, quantity=1, price_at_purchase=Decimal("1.00"), title="A", seller_id=7))
    with pytest.raises(DomainError):
        order.add_item(OrderItem(product_id=2, quantity=1, price_at_purchase=Decimal("1.00"), title="B", seller_id=8))
    assert order.seller_id == 7


def test_merged_line_keeps_its_seller() -> None:
    order = make_order()
    for _ in range(2):
        order.add_item(OrderItem(product_id=1, quantity=1, price_at_purchase=Decimal("1.00"), title="A", seller_id=7))
    assert [(item.quantity, item.seller_id) for item in order.items] == [(2, 7)]


def test_cancel_twice_forbidden() -> None:
    order = make_order()
    order.cancel()
    with pytest.raises(DomainError):
        order.cancel()


def _pending_order() -> Order:
    order = make_order()
    order.add_item(OrderItem(product_id=1, quantity=2, price_at_purchase=Decimal("2.50"), title="X", seller_id=7))
    order.submit()
    return order


@pytest.mark.parametrize("amount", ["4.99", "5.01", "0.01"])
def test_mark_paid_requires_the_exact_total(amount: str) -> None:
    order = _pending_order()
    with pytest.raises(DomainError):
        order.mark_paid("txn-1", amount=Decimal(amount))
    assert order.status == OrderStatus.PENDING_PAYMENT
    assert order.payment.status == PaymentStatus.PENDING


def test_mark_paid_accepts_the_exact_total() -> None:
    order = _pending_order()
    order.mark_paid("txn-1", amount=Decimal("5.00"))
    assert order.status == OrderStatus.PAID


@pytest.mark.parametrize("transaction_id", ["", "x" * 65])
def test_mark_paid_rejects_bad_transaction_id(transaction_id: str) -> None:
    with pytest.raises(InvalidValue):
        _pending_order().mark_paid(transaction_id, amount=Decimal("5.00"))
