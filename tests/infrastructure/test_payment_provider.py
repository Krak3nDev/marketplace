"""The HMAC payment adapter: only a correctly signed, well-formed notification becomes a PaymentConfirmation."""

import hashlib
import hmac
import json
from decimal import Decimal

import pytest

from marketplace.application.common.payment_provider import PaymentConfirmation, PaymentNotificationRejected
from marketplace.common.error_codes import ErrorCode
from marketplace.domain.exceptions import InvalidValue
from marketplace.domain.value_objects import Money
from marketplace.infrastructure.config import PaymentConfig
from marketplace.infrastructure.payment_provider import HmacPaymentProvider

SECRET = "test-webhook-secret"
PROVIDER = HmacPaymentProvider(PaymentConfig(webhook_secret=SECRET))


def _sign(body: bytes) -> str:
    return hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def _verify(body: bytes) -> PaymentConfirmation:
    return PROVIDER.verify_notification(body=body, signature=_sign(body))


def test_a_signed_notification_is_parsed() -> None:
    body = json.dumps({"order_id": 5, "transaction_id": "tx", "amount": "19.98"}).encode()
    assert PROVIDER.verify_notification(body=body, signature=f"  {_sign(body).upper()} ") == PaymentConfirmation(
        order_id=5, transaction_id="tx", amount=Money(Decimal("19.98"))
    )


@pytest.mark.parametrize("signature", [None, "", "00" * 32, "ünïcode"])
def test_an_unsigned_or_forged_notification_is_rejected(signature: str | None) -> None:
    with pytest.raises(PaymentNotificationRejected) as error:
        PROVIDER.verify_notification(body=b"{}", signature=signature)
    assert (error.value.code, error.value.message) == (
        ErrorCode.APP_PAYMENT_SIGNATURE_INVALID,
        "Payment notification signature is invalid",
    )


GOOD = {"order_id": 5, "transaction_id": "tx", "amount": "1.00"}


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"not json", "Payment notification is not JSON"),
        (b"[1, 2]", "Payment notification must be a JSON object"),
        (json.dumps({**GOOD, "order_id": "5"}).encode(), "order_id must be an integer"),
        (json.dumps({**GOOD, "order_id": True}).encode(), "order_id must be an integer"),
        (json.dumps({**GOOD, "transaction_id": 5}).encode(), "transaction_id must be a string"),
        (json.dumps({**GOOD, "amount": 1.0}).encode(), 'amount must be a decimal string, e.g. "19.98"'),
        (json.dumps({**GOOD, "amount": "one"}).encode(), "amount must be a decimal string"),
        (json.dumps({**GOOD, "amount": "NaN"}).encode(), "amount must be a finite number"),
    ],
)
def test_a_signed_but_malformed_notification_says_what_is_wrong(body: bytes, message: str) -> None:
    with pytest.raises(InvalidValue) as error:
        _verify(body)
    assert error.value.message == message
