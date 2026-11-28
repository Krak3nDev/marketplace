from dataclasses import dataclass

from marketplace.application.common.payment_provider import PaymentProvider
from marketplace.application.common.transaction_manager import (
    TransactionManager,
)
from marketplace.domain.entities.order.repository import OrderRepository
from marketplace.domain.exceptions import DomainError, EntityNotFound


@dataclass(frozen=True, slots=True)
class ConfirmPaymentRequest:
    body: bytes
    signature: str | None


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

    async def execute(self, data: ConfirmPaymentRequest) -> None:
        payment = self._payment_provider.verify_notification(body=data.body, signature=data.signature)

        # locked, so a repeated notification waits for the first one and then sees it applied
        order = await self._order_repo.by_id(payment.order_id, for_update=True)
        if order is None:
            raise EntityNotFound("order_id", payment.order_id)
        if order.payment.transaction_id == payment.transaction_id:
            return
        if await self._order_repo.by_transaction_id(payment.transaction_id) is not None:
            raise DomainError("Transaction is already recorded for another order")

        order.mark_paid(payment.transaction_id, amount=payment.amount)
        await self._tm.commit()
