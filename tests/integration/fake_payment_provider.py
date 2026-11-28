import hashlib
import hmac
import json
import os

import httpx


def notification(*, order_id: int, amount: str, transaction_id: str | None = None) -> bytes:
    payload = {"order_id": order_id, "transaction_id": transaction_id or f"tx-{os.urandom(6).hex()}", "amount": amount}
    return json.dumps(payload).encode()


def sign(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


class FakePaymentProvider:
    """Stands in for the external provider: after "charging" the buyer it calls our webhook.

    It signs with stdlib hmac on its own, so a bug in the app's verifier cannot hide behind shared code.
    """

    def __init__(self, client: httpx.AsyncClient, secret: str) -> None:
        self._client = client
        self._secret = secret

    def sign(self, body: bytes) -> str:
        return sign(self._secret, body)

    async def send(self, body: bytes, signature: str | bytes | None) -> httpx.Response:
        headers = {b"Content-Type": b"application/json"}
        if signature is not None:
            headers[b"X-Payment-Signature"] = signature.encode("latin-1") if isinstance(signature, str) else signature
        return await self._client.post("/payments/webhook", content=body, headers=headers)

    async def payment_succeeded(self, order_id: int, amount: str, transaction_id: str | None = None) -> httpx.Response:
        body = notification(order_id=order_id, amount=amount, transaction_id=transaction_id)
        return await self.send(body, self.sign(body))
