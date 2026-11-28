import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import assert_never

from marketplace.application.common.payment_provider import PaymentProvider
from marketplace.application.common.transaction_manager import TransactionManager, UniqueViolation
from marketplace.application.order.outcomes import OrderNotFound
from marketplace.domain.entities.order.enums import OrderStatus
from marketplace.domain.entities.order.order import (
    CancelledOrder,
    DraftOrder,
    FulfilledOrder,
    PaidOrder,
    PendingPaymentOrder,
    WrongAmount,
)
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.domain.value_objects import Money

__all__ = [
    "AmountMismatch",
    "ConfirmPaymentCommand",
    "ConfirmPaymentRequest",
    "OrderNotPayable",
    "PaymentAlreadyRecorded",
    "PaymentRecorded",
    "TransactionUsedElsewhere",
]


logger = logging.getLogger(__name__)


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
    expected: Money
    paid: Money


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
        match order:
            case PaidOrder() | FulfilledOrder() if order.transaction_id == payment.transaction_id:
                return PaymentAlreadyRecorded(order_id=order.id)
            case PendingPaymentOrder():
                if await self._order_repo.by_transaction_id(payment.transaction_id) is not None:
                    return TransactionUsedElsewhere(transaction_id=payment.transaction_id)
                paid = order.pay(transaction_id=payment.transaction_id, amount=payment.amount, now=datetime.now(UTC))
                if isinstance(paid, WrongAmount):
                    return AmountMismatch(order_id=order.id, expected=paid.expected, paid=paid.paid)
                try:
                    await self._order_repo.save(paid)
                    await self._tm.commit()
                except UniqueViolation:  # another order took this transaction id after our check
                    return TransactionUsedElsewhere(transaction_id=payment.transaction_id)
                logger.info("payment recorded for order %s: %s", order.id, payment.amount)
                return PaymentRecorded(order_id=order.id)
            case DraftOrder() | PaidOrder() | FulfilledOrder() | CancelledOrder():
                if await self._order_repo.by_transaction_id(payment.transaction_id) is not None:
                    return TransactionUsedElsewhere(transaction_id=payment.transaction_id)
                return OrderNotPayable(order_id=order.id, status=order.STATUS)
            case _:
                assert_never(order)
