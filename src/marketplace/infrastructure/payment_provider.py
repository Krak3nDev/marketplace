import hashlib
import hmac
import json
from decimal import Decimal, InvalidOperation

from marketplace.application.common.payment_provider import (
    PaymentConfirmation,
    PaymentNotificationRejected,
    PaymentProvider,
)
from marketplace.domain.exceptions import InvalidValue
from marketplace.domain.value_objects import Money
from marketplace.infrastructure.config import PaymentConfig


class HmacPaymentProvider(PaymentProvider):
    """Provider notifications signed with a shared secret.

    Body: JSON `{"order_id": int, "transaction_id": str, "amount": "decimal string"}`;
    header `X-Payment-Signature`: hex HMAC-SHA256 of the raw body under the webhook secret.
    """

    def __init__(self, config: PaymentConfig) -> None:
        self._secret = config.webhook_secret.encode()

    def verify_notification(self, *, body: bytes, signature: str | None) -> PaymentConfirmation:
        expected = hmac.new(self._secret, body, hashlib.sha256).hexdigest().encode()
        # bytes, not str: compare_digest raises TypeError on a non-ASCII str (a forged header would be a 500)
        if signature is None or not hmac.compare_digest(expected, signature.strip().lower().encode()):
            raise PaymentNotificationRejected()
        return _parse(body)


def _parse(body: bytes) -> PaymentConfirmation:
    try:
        data = json.loads(body)
    except ValueError as error:
        raise InvalidValue("Payment notification is not JSON") from error
    if not isinstance(data, dict):
        raise InvalidValue("Payment notification must be a JSON object")
    order_id = data.get("order_id")
    transaction_id = data.get("transaction_id")
    amount = data.get("amount")
    if not isinstance(order_id, int) or isinstance(order_id, bool):
        raise InvalidValue("order_id must be an integer")
    if not isinstance(transaction_id, str):
        raise InvalidValue("transaction_id must be a string")
    if not isinstance(amount, str):
        raise InvalidValue('amount must be a decimal string, e.g. "19.98"')
    try:
        parsed = Decimal(amount)
    except InvalidOperation as error:
        raise InvalidValue("amount must be a decimal string") from error
    if not parsed.is_finite():
        raise InvalidValue("amount must be a finite number")
    return PaymentConfirmation(order_id=order_id, transaction_id=transaction_id, amount=Money(parsed))
