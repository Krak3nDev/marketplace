from dataclasses import dataclass
from decimal import Decimal

from marketplace.application.common.payment_provider import PaymentProvider
from marketplace.application.common.transaction_manager import (
    TransactionManager,
)
from marketplace.application.order.outcomes import OrderNotFound
from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.domain.entities.order.repository import OrderRepository

__all__ = [
    "AmountMismatch",
    "ConfirmPaymentCommand",
    "ConfirmPaymentRequest",
    "OrderNotPayable",
    "PaymentAlreadyRecorded",
    "PaymentRecorded",
    "TransactionUsedElsewhere",
]


@dataclass(frozen=True, kw_only=True)
class ConfirmPaymentRequest:
    body: bytes
    signature: str | None


@dataclass(frozen=True, kw_only=True)
class PaymentRecorded:
    order_id: int


@dataclass(frozen=True, kw_only=True)
class PaymentAlreadyRecorded:
    """The provider repeated a notification that was applied before; nothing changed."""

    order_id: int


@dataclass(frozen=True, kw_only=True)
class AmountMismatch:
    order_id: int
    expected: Decimal
    paid: Decimal


@dataclass(frozen=True, kw_only=True)
class TransactionUsedElsewhere:
    transaction_id: str


@dataclass(frozen=True, kw_only=True)
class OrderNotPayable:
    """Cancelled, or already paid under another transaction."""

    order_id: int
    status: OrderStatus


class ConfirmPaymentCommand:
    """Handles the provider's "payment succeeded" notification; safe to receive the same one again."""

    def __init__(
        self,
        payment_provider: PaymentProvider,
        order_repo: OrderRepository,
        transaction_manager: TransactionManager,
    ) -> None:
        self._payment_provider = payment_provider
        self._order_repo = order_repo
        self._tm = transaction_manager

    async def execute(
        self, *, request: ConfirmPaymentRequest
    ) -> (
        PaymentRecorded
        | PaymentAlreadyRecorded
        | OrderNotFound
        | AmountMismatch
        | TransactionUsedElsewhere
        | OrderNotPayable
    ):
        # raises PaymentNotificationRejected (401) before anything is read when the signature is wrong
        payment = self._payment_provider.verify_notification(body=request.body, signature=request.signature)

        # locked, so a repeated notification waits for the first one and then sees it applied
        order = await self._order_repo.by_id(payment.order_id, for_update=True)
        if order is None:
            return OrderNotFound(order_id=payment.order_id)
        if order.payment.transaction_id == payment.transaction_id:
            return PaymentAlreadyRecorded(order_id=order.id)
        if await self._order_repo.by_transaction_id(payment.transaction_id) is not None:
            return TransactionUsedElsewhere(transaction_id=payment.transaction_id)
        if not order.is_payable:
            return OrderNotPayable(order_id=order.id, status=order.status)
        if payment.amount != order.total_amount:
            return AmountMismatch(order_id=order.id, expected=order.total_amount, paid=payment.amount)

        order.mark_paid(payment.transaction_id, amount=payment.amount)
        await self._tm.commit()
        return PaymentRecorded(order_id=order.id)
