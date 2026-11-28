from abc import abstractmethod
from dataclasses import dataclass
from typing import Protocol

from marketplace.common.error_codes import ErrorCode
from marketplace.common.exceptions import UnauthenticatedException
from marketplace.domain.value_objects import Money


@dataclass(frozen=True, slots=True)
class PaymentConfirmation:
    """The provider says: `amount` was charged for `order_id` under `transaction_id`."""

    order_id: int
    transaction_id: str
    amount: Money


class PaymentNotificationRejected(UnauthenticatedException):
    """The notification is not authentic (missing or wrong signature): 401 from the global handler."""

    def __init__(self, message: str = "Payment notification signature is invalid") -> None:
        super().__init__(code=ErrorCode.APP_PAYMENT_SIGNATURE_INVALID, message=message)


class PaymentProvider(Protocol):
    """Port to the payment provider: only its server-to-server notifications can mark an order paid."""

    @abstractmethod
    def verify_notification(self, *, body: bytes, signature: str | None) -> PaymentConfirmation:
        """Authenticate the raw notification, then parse it.

        Raises PaymentNotificationRejected when it is not signed by the provider,
        InvalidValue when it is signed but malformed.
        """
