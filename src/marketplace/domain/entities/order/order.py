from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Final, List

from marketplace.domain.entities.order.enums import (
    DeliveryStatus,
    OrderStatus,
    PaymentStatus,
)
from marketplace.domain.entities.order.order_item import OrderItem
from marketplace.domain.exceptions import DomainError, InvalidValue

__all__ = ["TRANSACTION_ID_MAX_LENGTH", "Order", "OrderItem", "Payment", "Delivery"]

TRANSACTION_ID_MAX_LENGTH: Final = 64


def _money(value: Decimal | int | float) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class Payment:
    """Immutable: SQLAlchemy does not track in-place changes of a composite, so every change makes a new one."""

    status: PaymentStatus = PaymentStatus.PENDING
    transaction_id: str | None = None
    paid_at: datetime | None = None

    def __composite_values__(
        self,
    ) -> tuple[PaymentStatus, str | None, datetime | None]:
        return (self.status, self.transaction_id, self.paid_at)

    def paid(self, transaction_id: str) -> "Payment":
        return Payment(status=PaymentStatus.PAID, transaction_id=transaction_id, paid_at=datetime.now(timezone.utc))


@dataclass(frozen=True, slots=True)
class Delivery:
    """Immutable for the same reason as Payment."""

    status: DeliveryStatus = DeliveryStatus.PENDING
    tracking_number: str | None = None
    address: str | None = None
    delivered_at: datetime | None = None

    def __composite_values__(
        self,
    ) -> tuple[DeliveryStatus, str | None, str | None, datetime | None]:
        return (
            self.status,
            self.tracking_number,
            self.address,
            self.delivered_at,
        )

    def shipped(self, tracking_number: str | None) -> "Delivery":
        return replace(self, status=DeliveryStatus.SHIPPED, tracking_number=tracking_number)

    def delivered(self) -> "Delivery":
        return replace(self, status=DeliveryStatus.DELIVERED, delivered_at=datetime.now(timezone.utc))


@dataclass
class Order:
    id: int = field(init=False)
    user_id: int
    items: List[OrderItem] = field(default_factory=list)
    status: OrderStatus = OrderStatus.DRAFT
    payment: Payment = field(default_factory=Payment)
    delivery: Delivery = field(default_factory=Delivery)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def add_item(self, item: OrderItem) -> None:
        if self.status in (OrderStatus.PAID, OrderStatus.FULFILLED):
            raise DomainError("Cannot modify a paid or fulfilled order")
        if self.items and item.seller_id != self.items[0].seller_id:
            raise DomainError("An order holds products of one seller; check out each seller separately")
        existing = next(
            (i for i in self.items if i.product_id == item.product_id),
            None,
        )
        if existing:
            # merge quantities
            new_qty = existing.quantity + item.quantity
            self.items.remove(existing)
            merged = OrderItem(
                product_id=item.product_id,
                quantity=new_qty,
                price_at_purchase=item.price_at_purchase,
                title=item.title,
                seller_id=item.seller_id,
            )
            self.items.append(merged)
        else:
            self.items.append(item)
        self.updated_at = datetime.now(timezone.utc)

    def remove_item(self, product_id: int) -> None:
        if self.status in (OrderStatus.PAID, OrderStatus.FULFILLED):
            raise DomainError("Cannot modify a paid or fulfilled order")
        self.items = [i for i in self.items if i.product_id != product_id]
        self.updated_at = datetime.now(timezone.utc)

    @property
    def seller_id(self) -> int | None:
        """The one seller of every line (add_item keeps orders single-seller); None for an empty or legacy order."""
        return self.items[0].seller_id if self.items else None

    @property
    def total_amount(self) -> Decimal:
        return _money(sum(item.line_total for item in self.items))

    def submit(self) -> None:
        if not self.items:
            raise DomainError("Order must have at least one item")
        self.status = OrderStatus.PENDING_PAYMENT
        self.updated_at = datetime.now(timezone.utc)

    @property
    def is_payable(self) -> bool:
        return self.status in (OrderStatus.PENDING_PAYMENT, OrderStatus.DRAFT)

    def mark_paid(self, transaction_id: str, *, amount: Decimal) -> None:
        """Record a payment the provider confirmed; it must cover exactly the order total."""
        if not transaction_id or len(transaction_id) > TRANSACTION_ID_MAX_LENGTH:
            raise InvalidValue(f"Transaction id must be 1-{TRANSACTION_ID_MAX_LENGTH} characters")
        if not self.is_payable:
            raise DomainError("Order is not payable in current status")
        if amount != self.total_amount:
            raise DomainError(f"Paid amount {amount} does not match order total {self.total_amount}")
        self.payment = self.payment.paid(transaction_id)
        self.status = OrderStatus.PAID
        self.updated_at = datetime.now(timezone.utc)

    def mark_fulfilled(self, tracking_number: str | None = None) -> None:
        if self.status != OrderStatus.PAID:
            raise DomainError("Only paid orders can be fulfilled")
        self.delivery = self.delivery.shipped(tracking_number or self.delivery.tracking_number)
        self.status = OrderStatus.FULFILLED
        self.updated_at = datetime.now(timezone.utc)

    def cancel(self) -> None:
        if self.status in (OrderStatus.PAID, OrderStatus.FULFILLED):
            raise DomainError("Cannot cancel paid or fulfilled order")
        if self.status == OrderStatus.CANCELLED:
            raise DomainError("Order is already cancelled")
        self.status = OrderStatus.CANCELLED
        self.updated_at = datetime.now(timezone.utc)
