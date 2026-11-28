"""An order is a sum type: one class per state, so a state's data exists exactly when the state does.

`DraftOrder | PendingPaymentOrder | PaidOrder | FulfilledOrder | CancelledOrder` share one table
(single-table inheritance on `status`). A transition never mutates the object: it returns the next
state as a new object with the same id, which the repository writes over the same row
(`OrderRepository.save`). Calling a transition a state does not have (paying a paid order, shipping
an unpaid one) is a type error, not a runtime check.
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import ClassVar, Final

from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.domain.entities.order.order_item import OrderItem
from marketplace.domain.exceptions import DomainError, InvalidValue

__all__ = [
    "TRACKING_NUMBER_MAX_LENGTH",
    "TRANSACTION_ID_MAX_LENGTH",
    "AnyOrder",
    "CancelledOrder",
    "DraftOrder",
    "EmptyOrder",
    "FulfilledOrder",
    "Order",
    "OrderItem",
    "PaidOrder",
    "PendingPaymentOrder",
    "WrongAmount",
]

TRANSACTION_ID_MAX_LENGTH: Final = 64
TRACKING_NUMBER_MAX_LENGTH: Final = 128


def _money(value: Decimal | int) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True, kw_only=True)
class WrongAmount:
    """The provider charged a different amount than the order total."""

    expected: Decimal
    paid: Decimal


@dataclass(frozen=True, kw_only=True)
class EmptyOrder:
    """A draft without lines cannot be submitted."""


@dataclass(kw_only=True)
class Order:
    """What every state has. Abstract: only the states below are created and loaded."""

    STATUS: ClassVar[OrderStatus]

    id: int = field(init=False)
    user_id: int
    items: list[OrderItem]
    created_at: datetime
    updated_at: datetime

    @property
    def seller_id(self) -> int | None:
        """The one seller of every line (orders are single-seller); None for an empty or legacy order."""
        return self.items[0].seller_id if self.items else None

    @property
    def total_amount(self) -> Decimal:
        return _money(sum((item.line_total for item in self.items), Decimal(0)))


@dataclass(kw_only=True)
class DraftOrder(Order):
    """Being assembled at checkout. The application never stores a draft; old rows may still be drafts."""

    STATUS: ClassVar[OrderStatus] = OrderStatus.DRAFT

    def add_item(self, item: OrderItem) -> None:
        if self.items and item.seller_id != self.items[0].seller_id:
            raise DomainError("An order holds products of one seller; check out each seller separately")
        existing = next((line for line in self.items if line.product_id == item.product_id), None)
        if existing is None:
            self.items.append(item)
            return
        self.items.remove(existing)
        self.items.append(
            OrderItem(
                product_id=item.product_id,
                quantity=existing.quantity + item.quantity,
                price_at_purchase=item.price_at_purchase,
                title=item.title,
                seller_id=item.seller_id,
            )
        )

    def submit(self, *, now: datetime) -> "PendingPaymentOrder | EmptyOrder":
        if not self.items:
            return EmptyOrder()
        return PendingPaymentOrder(user_id=self.user_id, items=self.items, created_at=self.created_at, updated_at=now)

    def cancel(self, *, now: datetime) -> "CancelledOrder":
        cancelled = CancelledOrder(
            user_id=self.user_id, items=self.items, created_at=self.created_at, updated_at=now, cancelled_at=now
        )
        cancelled.id = self.id
        return cancelled


@dataclass(kw_only=True)
class PendingPaymentOrder(Order):
    STATUS: ClassVar[OrderStatus] = OrderStatus.PENDING_PAYMENT

    def pay(self, *, transaction_id: str, amount: Decimal, now: datetime) -> "PaidOrder | WrongAmount":
        """Record a payment the provider confirmed; it must cover exactly the order total."""
        if not transaction_id or len(transaction_id) > TRANSACTION_ID_MAX_LENGTH:
            raise InvalidValue(f"Transaction id must be 1-{TRANSACTION_ID_MAX_LENGTH} characters")
        if amount != self.total_amount:
            return WrongAmount(expected=self.total_amount, paid=amount)
        paid = PaidOrder(
            user_id=self.user_id,
            items=self.items,
            created_at=self.created_at,
            updated_at=now,
            transaction_id=transaction_id,
            paid_at=now,
        )
        paid.id = self.id
        return paid

    def cancel(self, *, now: datetime) -> "CancelledOrder":
        cancelled = CancelledOrder(
            user_id=self.user_id, items=self.items, created_at=self.created_at, updated_at=now, cancelled_at=now
        )
        cancelled.id = self.id
        return cancelled


@dataclass(kw_only=True)
class PaidOrder(Order):
    STATUS: ClassVar[OrderStatus] = OrderStatus.PAID

    transaction_id: str
    paid_at: datetime

    def ship(self, *, tracking_number: str | None, now: datetime) -> "FulfilledOrder":
        if tracking_number is not None and not 1 <= len(tracking_number) <= TRACKING_NUMBER_MAX_LENGTH:
            raise InvalidValue(f"Tracking number must be 1-{TRACKING_NUMBER_MAX_LENGTH} characters")
        fulfilled = FulfilledOrder(
            user_id=self.user_id,
            items=self.items,
            created_at=self.created_at,
            updated_at=now,
            transaction_id=self.transaction_id,
            paid_at=self.paid_at,
            tracking_number=tracking_number,
            shipped_at=now,
        )
        fulfilled.id = self.id
        return fulfilled


@dataclass(kw_only=True)
class FulfilledOrder(Order):
    STATUS: ClassVar[OrderStatus] = OrderStatus.FULFILLED

    transaction_id: str
    paid_at: datetime
    tracking_number: str | None
    shipped_at: datetime


@dataclass(kw_only=True)
class CancelledOrder(Order):
    STATUS: ClassVar[OrderStatus] = OrderStatus.CANCELLED

    cancelled_at: datetime


type AnyOrder = DraftOrder | PendingPaymentOrder | PaidOrder | FulfilledOrder | CancelledOrder
