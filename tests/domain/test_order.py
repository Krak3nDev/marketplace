from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from marketplace.common.exceptions import InvalidValue as CodedInvalidValue
from marketplace.domain.entities.order.order import (
    CancelledOrder,
    DraftOrder,
    EmptyOrder,
    FulfilledOrder,
    PaidOrder,
    PendingPaymentOrder,
    WrongAmount,
)
from marketplace.domain.entities.order.order_item import OrderItem
from marketplace.domain.exceptions import DomainError, InvalidValue
from marketplace.domain.value_objects import DiscountPercent, Money, Quantity

T0 = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
T1 = T0 + timedelta(minutes=5)
T2 = T0 + timedelta(minutes=10)


def _line(product_id: int = 1, quantity: int = 2, price: str = "2.50", seller_id: int = 7) -> OrderItem:
    return OrderItem(
        product_id=product_id,
        quantity=Quantity(quantity),
        price_at_purchase=Money(Decimal(price)),
        title="X",
        seller_id=seller_id,
    )


def _draft() -> DraftOrder:
    return DraftOrder(user_id=1, items=[], created_at=T0, updated_at=T0)


def _pending() -> PendingPaymentOrder:
    draft = _draft()
    draft.add_item(_line())
    pending = draft.submit(now=T0)
    assert isinstance(pending, PendingPaymentOrder)
    pending.id = 42  # as if stored
    return pending


def test_draft_merges_the_same_product_and_totals() -> None:
    draft = _draft()
    draft.add_item(_line(quantity=1, price="5.00"))
    draft.add_item(_line(quantity=2, price="5.00"))
    assert [(item.quantity, item.seller_id) for item in draft.items] == [(Quantity(3), 7)]
    assert draft.total_amount == Money(Decimal("15.00"))


def test_draft_holds_products_of_one_seller() -> None:
    draft = _draft()
    draft.add_item(_line(seller_id=7))
    with pytest.raises(DomainError):
        draft.add_item(_line(product_id=2, seller_id=8))
    assert draft.seller_id == 7


def test_empty_draft_cannot_be_submitted() -> None:
    assert _draft().submit(now=T0) == EmptyOrder()


def test_pay_returns_a_paid_order_with_the_same_id() -> None:
    paid = _pending().pay(transaction_id="tx-1", amount=Money(Decimal("5.00")), now=T1)
    assert isinstance(paid, PaidOrder)
    assert (paid.id, paid.transaction_id, paid.paid_at, paid.updated_at) == (42, "tx-1", T1, T1)


@pytest.mark.parametrize("amount", ["4.99", "5.01", "0.01"])
def test_pay_requires_the_exact_total(amount: str) -> None:
    assert _pending().pay(transaction_id="tx-1", amount=Money(Decimal(amount)), now=T1) == WrongAmount(
        expected=Money(Decimal("5.00")), paid=Money(Decimal(amount))
    )


@pytest.mark.parametrize("transaction_id", ["", "x" * 65])
def test_pay_rejects_a_bad_transaction_id(transaction_id: str) -> None:
    with pytest.raises(InvalidValue):
        _pending().pay(transaction_id=transaction_id, amount=Money(Decimal("5.00")), now=T1)


def test_ship_keeps_the_payment() -> None:
    paid = _pending().pay(transaction_id="tx-1", amount=Money(Decimal("5.00")), now=T1)
    assert isinstance(paid, PaidOrder)
    shipped = paid.ship(tracking_number="TRK-1", now=T2)
    assert (shipped.id, shipped.transaction_id, shipped.paid_at) == (42, "tx-1", T1)
    assert (shipped.tracking_number, shipped.shipped_at, shipped.updated_at) == ("TRK-1", T2, T2)


def test_cancel_a_pending_order() -> None:
    cancelled = _pending().cancel(now=T1)
    assert isinstance(cancelled, CancelledOrder)
    assert (cancelled.id, cancelled.cancelled_at) == (42, T1)


def test_states_only_have_their_own_transitions() -> None:
    # paying twice, shipping an unpaid order or cancelling a paid one are type errors, not runtime checks
    assert not hasattr(PaidOrder, "pay") and not hasattr(PaidOrder, "cancel")
    assert not hasattr(PendingPaymentOrder, "ship")
    assert not any(hasattr(CancelledOrder, name) for name in ("pay", "ship", "cancel"))
    assert not any(hasattr(FulfilledOrder, name) for name in ("pay", "ship", "cancel"))


@pytest.mark.parametrize("amount", ["-0.01", "0.001", "100000000.00", "NaN", "Infinity"])
def test_money_rejects_amounts_a_price_column_cannot_hold(amount: str) -> None:
    with pytest.raises(CodedInvalidValue):
        Money(Decimal(amount))


def test_money_rounds_only_when_applying_a_discount() -> None:
    assert Money(Decimal("9.9")) == Money(Decimal("9.90"))
    assert Money(Decimal("10.00")).minus(DiscountPercent(15)) == Money(Decimal("8.50"))
    assert Money(Decimal("0.05")).minus(DiscountPercent(50)) == Money(Decimal("0.03"))  # 0.025 -> half-up
    assert Money(Decimal("2.50")).times(Quantity(3)) == Money(Decimal("7.50"))


@pytest.mark.parametrize("value", [0, -1, 2_147_483_648])
def test_quantity_is_at_least_one_and_fits_the_column(value: int) -> None:
    with pytest.raises(CodedInvalidValue):
        Quantity(value)


@pytest.mark.parametrize("value", [-1, 101])
def test_discount_is_0_to_100_percent(value: int) -> None:
    with pytest.raises(CodedInvalidValue):
        DiscountPercent(value)


def test_quantities_add_up() -> None:
    assert Quantity(2) + Quantity(3) == Quantity(5)


def test_a_stored_draft_can_be_cancelled() -> None:
    draft = _draft()
    draft.add_item(_line())
    draft.id = 7  # old rows may still be drafts
    cancelled = draft.cancel(now=T1)
    assert (cancelled.id, cancelled.user_id, cancelled.items, cancelled.created_at) == (7, 1, draft.items, T0)
    assert (cancelled.updated_at, cancelled.cancelled_at) == (T1, T1)


def test_submit_keeps_the_draft_and_merged_lines() -> None:
    draft = _draft()
    draft.add_item(_line(product_id=5, quantity=1))
    draft.add_item(_line(product_id=5, quantity=2))
    pending = draft.submit(now=T1)
    assert isinstance(pending, PendingPaymentOrder)
    assert (pending.user_id, pending.created_at, pending.updated_at) == (1, T0, T1)
    [line] = pending.items
    assert (line.product_id, line.title, line.quantity, line.seller_id) == (5, "X", Quantity(3), 7)


def test_ship_without_a_tracking_number() -> None:
    paid = _pending().pay(transaction_id="tx-1", amount=Money(Decimal("5.00")), now=T1)
    assert isinstance(paid, PaidOrder)
    assert paid.ship(tracking_number=None, now=T2).tracking_number is None


@pytest.mark.parametrize(("length", "accepted"), [(64, True), (65, False)])
def test_transaction_id_length_boundary(length: int, accepted: bool) -> None:
    def pay() -> object:
        return _pending().pay(transaction_id="t" * length, amount=Money(Decimal("5.00")), now=T1)

    if accepted:
        assert isinstance(pay(), PaidOrder)
    else:
        with pytest.raises(InvalidValue, match="^Transaction id must be 1-64 characters$"):
            pay()


@pytest.mark.parametrize(("length", "accepted"), [(1, True), (128, True), (0, False), (129, False)])
def test_tracking_number_length_boundary(length: int, accepted: bool) -> None:
    paid = _pending().pay(transaction_id="tx-1", amount=Money(Decimal("5.00")), now=T1)
    assert isinstance(paid, PaidOrder)
    if accepted:
        assert paid.ship(tracking_number="T" * length, now=T2).tracking_number == "T" * length
    else:
        with pytest.raises(InvalidValue, match="^Tracking number must be 1-128 characters$"):
            paid.ship(tracking_number="T" * length, now=T2)


def test_an_order_line_cannot_be_free() -> None:
    with pytest.raises(InvalidValue, match="^Price must be greater than zero$"):
        _line(price="0.00")
